# Difficulty ladders: how to measure "the hardest task a system can do"

*Literature strand for the client's benchmark thread. Problem Expert's researcher, 2026-12-14. Facts checked on the web on this date against primary sources where possible; anything taken only from secondary sources, self-reports or memory is marked.*

## The point

- **Report the frontier as the 50% point of a fitted curve, not "the highest rung reached".** METR's time horizon, Epoch's capability index, IRT and Elo all fit a logistic curve of success against item difficulty and read off where it crosses 50% (and 80%). A single "highest rung" is luck-driven and has no error bar. So: several seeds per rung, a fitted horizon, a bootstrap interval.
- **Make the difficulty axis structural, then calibrate it; don't use human time.** Human baselines are costly: only about 9% of METR's latest time estimates come from real baselines. We can measure structure directly (verified sub-results, graph depth and width, how many intermediate nodes are hidden) and calibrate it with an IRT fit on a small reference panel of systems.
- **The budget is part of the measurement, and matched-budget baselines are essential.** A horizon only means something at a stated budget, and agents often don't use extra budget (METR's long single agents plateaued; BATS found ReAct agents hit a ceiling). At equal tokens, self-consistency or best-of-k often matches or beats elaborate multi-agent schemes (Wang et al. 2024; Tran & Kiela 2026). METR's November 2026 swarms beat best-of-k only on a decomposable task with exact feedback.
- **Static public sets saturate in about a year, so the ladder must be generated.** miniF2F is at about 99%; PutnamBench has self-reported 100% claims and now ranks entries cheapest-first; METR's TH1.1 saturated within about a year. Generators with depth and width knobs (DyVal, GSM-∞, Reasoning Gym, TaskCraft) give rungs at will and fresh instances against contamination.
- **Formal-math sets grade by where problems come from, not by structure, and hide the intermediate lemmas.** Only a few recent sets force agents to build infrastructure (FATE-X, AutoformBench, Vero, the LeanMarathon setting): the places where coordination plausibly matters, and the hardest. The colleague's Lean sets (depth in a reference lemma DAG) are closer to our idea than any public benchmark.
- **No coding benchmark scales dependency depth or width on purpose.** Whole-project builds (Commit0, NL2Repo, MirrorCode, Zero2Repo) vary in size only naturally; the size-scaled synthetic sets (CABRA, Codoku) are single-agent puzzles. A code ladder with a controllable module DAG must be built. Copy Zero2Repo's validation: the reference implementation must pass, wrong mutants must fail.
- **One shape fits both domains.** Node = statement + checker; edge = dependency. Knobs: number of nodes, depth, width, how hard each node is, and the share of intermediate nodes given versus hidden. Hidden nodes test decomposition; given nodes test parallel work and integration. Vary them separately.
- **Expect compounding.** With per-step success p, the length completed at success rate s is about ln s / ln p (Sinha et al. 2025), and accuracy decays sigmoidally with graph size (GSM-∞, DyVal). A coordination mechanism should show up as a *slower decay* (a later 50% crossing at the same budget), not as a uniform lift.

## 1. Measuring a frontier rather than a pass rate

**METR task time horizon.** Each task's difficulty is the time a skilled human takes. Success is fitted as a logistic function of log human time; the 50% horizon is where predicted success is 50% (the 80% horizon is shorter). Intervals come from bootstrapping over task families, tasks and runs. Versions:
- TH1 (March 2025): doubling about every 7 months.
- TH1.1 (January 2026): 228 tasks; 31 take 8 hours or more, but only 5 of those have measured baselines. Doubling since 2024: about 89 days.
- TH2 (November 2026): 36 harder tasks in 12 families, split into verifiable and judgment subsets. Combined doubling: about 3.6 months. Frontier pooled 50% horizons: about 40 hours, with upper bounds past 1,000 hours.

*Pros:* an interpretable unit; one number per system with an interval; tolerates mixed task sizes. *Cons:* baselines are costly (now mostly researcher estimates); results are sensitive to which tasks are in the suite and to the scaffold (the Vivaria-to-Inspect move shifted some models); the ceiling keeps running out; budgets are set "to plateau performance", the opposite of our fixed-budget question.

**METR's TH2 swarm experiments are the closest existing measurement to ours.** Agents shared a forum-style board with no leader and were compared with best-of-k at matched total token spend.
- They helped consistently only on nanoGPT speedrunning: decomposable, exact grades, 5 agents.
- They hurt where agents built their own feedback loops (overfitting to self-made validation sets).
- They were mixed on serial or coordination tasks; once, a self-appointed coordinator became a bottleneck.
- Results were sensitive to prompts and organisation, with no clean relation to swarm size; the experiments cost about $500k in tokens.

Effects are small and fragile; expect the same.

**IRT and calibrated item banks.** IRT models P(success) = σ(a·(θ_system − b_item)): an ability θ per system, and a difficulty b and discrimination a per item.
- Epoch's Capabilities Index fits this per benchmark (Bayesian); its slope says how fast a benchmark will saturate.
- "Agent psychometrics" (Ge et al. 2026) predicts per-task success on agentic coding benchmarks. It splits ability into an LLM part and a scaffold part, which is exactly our "model vs organisation" split, and it predicts a new task's difficulty from its features without running agents.
- ATLAS uses calibrated banks for adaptive testing: give each system the most informative items.

*Pros:* systems and tasks on one scale; horizons comparable across ladders; tolerates missing data; adaptive testing saves budget. *Cons:* needs a calibration panel; item parameters drift as models change; one ability dimension, while coordination may be a second.

**Elo.** CodeElo submits to Codeforces and inherits problem difficulty from the human solver population; arena Elo needs head-to-head matches. For verifiable tasks, rating systems against tasks reduce to a Rasch model, and borrowing a human calibration isn't possible for synthetic tasks. Elo adds nothing over IRT for us.

**Performance-vs-budget curves.**
- Repeated sampling raises coverage roughly log-linearly in the number of samples (Large Language Monkeys; from memory).
- HAL (ICLR 2026) plots accuracy–cost Pareto frontiers over 21,730 rollouts. Higher reasoning effort *reduced* accuracy in 21 of 36 runs. A follow-up finds 27 of 35 frontier steps statistically unresolved, and reported costs off by up to 11.7×.
- Cost-of-pass (expected dollars per correct solution) is a clean efficiency measure for the client's second axis.
- Complex reasoning strategies mostly win through extra compute, and debate and Reflexion can degrade as budget grows (Wang et al., EMNLP 2024). Single agents match or beat multi-agent systems on multi-hop reasoning at equal thinking budgets (Tran & Kiela 2026).

So every mechanism must be compared at equal budget with best-of-k and with one long-running agent.

**"How far up a ladder."** GSM-∞ and DyVal plot decay against a graph-complexity parameter: a ladder with a logistic fit. Sinha et al. derive the horizon from per-step accuracy. This is the cleanest match to our structural idea.

**With a fixed budget B,** the horizon becomes "the largest graph completed at 50% within B tokens". Two designs:
1. **One fixed B for every rung:** the horizon is where the budget runs out, so capability and efficiency mix.
2. **B scaled to each rung's reference cost:** this separates the two.

The client's two measures map onto (1) the horizon at fixed B and (2) cost-of-pass at a fixed rung.

## 2. Graded formal-math benchmarks

- **miniF2F:** 488 olympiad/AMC/AIME problems, graded by source. Saturated (Seed-Prover 99.6%, Hilbert 99.2%).
- **ProofNet:** 371 undergraduate textbook exercises (Lean 3; Lean 4 ports exist). Current state of the art not checked.
- **PutnamBench:** 672 Lean problems on the leaderboard. Seed-Prover had 331/657 (July 2025), Hilbert 462/660. In 2026, Aleph (August) and NEAR AI (September) both *claim* 672/672: self-reports, leaderboard rows not read. It now ranks entries cheapest-first.
- **FormalMATH:** 5,560 autoformalized statements, olympiad to undergraduate (Lite: 425). 16.46% best at release (May 2025); reviewers found misformalized statements.
- **Lean Workbook:** about 57k autoformalized contest problems, plus about 83k in "Plus". A training corpus, not a ladder.
- **miniCTX:** 762 theorems from 6 real Lean projects, each proved *in context* using the project's own definitions and lemmas. v2 adds post-November-2024 theorems (size not checked). The closest public analogue of a shared lemma library, but the lemmas are given, not built.
- **ProverBench** (DeepSeek-Prover-V2): 325 problems, 15 of them from AIME 2024–25.
- **FATE:** algebra in three tiers: M (150, undergraduate), H (100, graduate), X (100, beyond PhD qualifying). FATE-X goes beyond Mathlib, so new definitions and auxiliary lemmas are needed. Best at release: about 3% pass@64 on H, 0% on X. The best research-level top rungs, but tiers are coarse and human-labelled.
- **AutoformBench** (Meta, October 2026): 341 tasks from 24 advanced sources. The informal proof is given; the agent builds the missing definitions, lemmas and infrastructure, and success tracks infrastructure more than domain. "Tens of millions of tokens for half the tasks" is from a secondary summary, not the abstract.
- **Vero** (August 2026): 43 multi-module Lean repositories needing implementations and proofs together; best agent fully solves 27. Spans code and math.
- **VeriSoftBench:** 500 proof obligations from verification repositories; Goedel-Prover-V2 solves about 5%.

**Methods that build libraries or split goals.**
- LEGO-Prover grows a library of 20,000+ verified lemmas while proving miniF2F.
- LeanAgent learns continually across 23 repositories, ordered by a theorem-complexity curriculum; it proved 162 previously-`sorry` theorems.
- DreamProver (2026) evolves a compact library of transferable lemmas.
- DeepSeek-Prover-V2 sketches a proof and leaves `sorry` subgoals for a small prover.
- Hilbert decomposes recursively (reasoner, prover, retriever, verifier); the reasoner model mattered more than the prover, an early role-assignment result.
- Seed-Prover keeps a lemma pool across runs.

**Explicit multi-agent Lean settings.**
- LeanMarathon (June 2026): a shared blueprint DAG in one Lean file; four agents with set duties; proved bottom-up in parallel, CI-gated rounds; 258 lemmas for 7 targets from Erdős-problem papers.
- Market-mediated proving (private and public libraries, merged after verification) and the "Choir" protocol: seen as snippets or titles only.

**The colleague's sets** (`lean/README.md`, `lean/reference-dag*.md`): 42 reference theorems and 8 posted targets. Difficulty = depth in the reference proof DAG (1 + the deepest lemma used), up to 7, with bounty 4·2^(depth−1). Intermediate lemmas are hidden. Caveat (theirs): the depth is one route, and shorter ones may exist.

**Read-across:** public sets give a coarse ladder by source (miniF2F → Putnam → FATE-H → FATE-X/AutoformBench). Only the top rungs require building intermediate results. None has a controllable dependency graph, and none is designed for agents sharing lemmas.

## 3. Graded coding benchmarks with growing dependency structure

- **Commit0** (ICLR 2025): 54 Python libraries implemented from spec, skeleton and unit tests. "Lite" is the 16 libraries with fewer functions, so size is the implicit difficulty. Partial credit = share of tests passed. At release: 21.46% on lite, under 7% on all; current scores not checked.
- **NL2Repo-Bench** (ICML 2026): 104 tasks; a requirements document (about 19k tokens) and an empty workspace; scored by the upstream pytest suite. Average pass rate under 40%. Its failure modes look like coordination failures: stopping early, losing global coherence, fragile cross-file dependencies.
- **Zero2Repo** (September 2026): 11 tasks in four languages; a requirements document, an interface contract and hidden tests. Best agent 10/11, so near-saturated at release, but the validation recipe is worth copying (no LLM judge).
- **MirrorCode** (Epoch and METR): reimplement whole command-line programs without their source; about 34% of tests held out. Best model 56%; the largest runs cost $2,600 over 19 days. The originals are public, so contamination is a worry.
- **DevBench (22), ProjectEval (20 tasks, 284 tests), ProjDevBench (20):** small from-scratch builds with no difficulty structure.
- **CABRA** (October 2026): 6,840 synthetic call-graph tasks with a size knob on four axes. LLM accuracy falls with size, but agents stay near-perfect using tools like grep. Size alone may not be hard for agents.
- **Codoku** (September 2026): 300 generated "code sudoku" puzzles with a size knob; frontier models solve about half of the large ones. Renewable, but single-agent-sized.
- SWE-bench Pro/rebench, Terminal-Bench, MSEval and CAID's manager-worker result on Commit0 are in `../benchmark-survey.md`.

**Read-across:** natural size (functions per library, commands per tool) is the only ladder in real-project coding sets. Depth of the module graph is never controlled.

## 4. Procedurally generated task graphs

**General reasoning.**
- DyVal (ICLR 2024): tasks from generated DAGs; depth and width set complexity. Models that looked strong on static sets did poorly.
- GSM-∞ (ICML 2025): computational graphs written as word problems; knobs for the number of operations and distractor nodes. Accuracy decays sigmoidally.
- Reasoning Gym (NeurIPS 2025): 100+ generators with difficulty parameters and code verifiers. ReSyn (2026) has an LLM write both generator and verifier.
- TaskCraft (ICLR 2026): grows atomic tool tasks by *depth* (one answer feeds the next sub-problem) and *width* (independent sub-problems combined). Only each increment is verified, a cheap way to keep long generated tasks correct.
- Faith and Fate (2023; from memory): accuracy collapses as computation-graph depth and width grow.

**Formal math.**
- INT (ICLR 2021) generates inequality theorems from field axioms, with knobs for 6 generalization types (axiom combinations and proof length, from memory).
- "Lean meets theoretical computer science" generates unlimited Lean theorem-proof pairs from Busy Beaver and mixed Boolean-arithmetic families; DeepSeek-Prover-V2 solves about 57.5% and 12% respectively.
- An unnamed OpenReview submission generates deep Lean proofs by forward reasoning from Lean Workbook states, with depth settings (snippets only).
- Mathlib mutation and conjecturing pipelines (STP, Alchemy) make training data, not ladders (not checked in detail).

**Code.** CABRA and Codoku have size knobs; SWE-smith and R2E synthesize bugs at scale. I found no generator of multi-module *specifications* with a controllable dependency DAG and hidden tests. That is the gap we would fill.

**What the generator work shows:**
1. Accuracy against graph size is smooth and logistic-like, so a fitted horizon is well-posed.
2. Fresh generation defeats contamination.
3. Making generated items correct is the main cost. Fixes: verify only increments (TaskCraft); check that the reference passes and mutants fail (Zero2Repo).
4. Tools can game pure size (CABRA), so per-node hardness needs its own knob.

## 5. One ladder for math and coding

1. **The task model.** A task is a DAG of nodes, each a statement plus a checker: a Lean theorem checked by the kernel with banned tactics, or a module interface with hidden unit tests. Edges are dependencies (a cited lemma, an imported module); the target is the root. Partial credit = verified nodes, weighted by reference cost.
2. **The knobs.** Each rung fixes:
   - N nodes and depth D (width W ≈ N/D);
   - per-node hardness h, calibrated by the single-agent solve rate on that node alone;
   - visibility v of intermediate nodes: given, interfaces only, or hidden (the colleague's design);
   - coupling: how much a node depends on definitions or APIs that the agents themselves design.

   Wide graphs with given nodes reward parallel work; deep graphs with hidden nodes reward decomposition.
3. **The difficulty value.** Fit an IRT difficulty b for each item on a small panel: a single agent, best-of-k, and a simple manager–worker, all at the same budget. Check that b is predictable from (N, D, h, v), which Agent psychometrics suggests is feasible. Report each mechanism's horizon in rung units with bootstrap intervals, at 2–3 budgets.
4. **The generators.** Math: parameterized theory families (like the colleague's sequence, sorting and matrix areas, or algorithmic families like Busy Beaver), generating the reference proof DAG alongside and reporting depth as "≤ reference depth". Code: generated specs with a module DAG, a reference implementation, hidden tests and mutant checks. Anchor both to a few real items (Commit0-lite libraries, FATE-H or AutoformBench tasks) to test whether synthetic horizons predict real ones.
5. **Baselines on every rung.** Run a single agent and best-of-k at equal budget on every rung. A mechanism "achieves harder tasks" only if its 50% crossing is higher than both.

## Main benchmarks

| Name | Domain | Difficulty defined by | Explicit intermediate steps? | Size | Saturation / contamination | Multi-agent fit |
|---|---|---|---|---|---|---|
| METR time horizon (TH1.1, TH2) | Software, ML, research | Human expert time; logistic 50%/80% fit | No | 228 + 36 tasks | TH1.1 saturated within a year; mostly estimated times | Swarm vs best-of-k results exist; mostly private tasks |
| miniF2F | Olympiad math (Lean) | Source | No | 488 | Saturated (≈99%); public | Low |
| ProofNet | Undergraduate math | Source | No | 371 | Not checked; public | Low |
| PutnamBench | Competition math | Source | No | 672 (Lean) | Claimed 100% (self-reported, 2026) | Low |
| FormalMATH | Olympiad–undergraduate | Source tiers | No | 5,560 (Lite 425) | 16% at release; formalization errors | Low |
| Lean Workbook | Contest math | None (training set) | No | ~57k + ~83k | Training corpus | Low |
| miniCTX (v2) | Real Lean projects | Context dependence | Context lemmas given | 762 (v2 not checked) | v2 uses post-cutoff theorems | Medium (shared library given) |
| ProverBench | Mixed | Source | No | 325 | Not checked | Low |
| FATE-M/H/X | Algebra, research level | Human tier; X beyond Mathlib | No; X needs new lemmas and definitions | 150/100/100 | ~3% H, 0% X at release | High at top rungs |
| AutoformBench | Advanced math | Infrastructure needed | Informal proof given; formal lemmas built | 341 | New (Oct 2026) | High |
| Vero | Verified code (Lean) | Repository; not defined | Multi-module | 43 | 27/43 best | High |
| Colleague's Lean sets | Elementary math (Lean, no Mathlib) | Depth in reference lemma DAG | Hidden, reference DAG known | 42 theorems / 8 targets; nt3 23 targets | Reference proofs public since 2026-11-09 | High (built for it) |
| Commit0 | Python libraries | Size (lite = fewer functions) | Function stubs given | 54 (lite 16) | 2024: 21% lite; public libraries | High (CAID manager–worker +14.7) |
| NL2Repo-Bench | Python libraries from documentation | Varies, not controlled | No | 104 | <40% avg pass; upstream repositories public | High |
| Zero2Repo | Multi-language repositories | Not defined | Interface contract | 11 | 10/11 solved | Medium |
| MirrorCode | Reimplement CLI programs | Program size; cost | No | Not checked | 56% best; originals public | High but very costly |
| DevBench / ProjectEval / ProjDevBench | Small projects | Not structured | Partly | 22 / 20 / 20 | Low–medium | Medium |
| CABRA | Synthetic code understanding | Size parameter, 4 axes | n/a | 6,840 | Agents near-perfect | Low |
| Codoku | Synthetic program synthesis | Puzzle size | n/a | 300; renewable | ~50% large | Low |
| DyVal / GSM-∞ | Synthetic reasoning | DAG depth, width, operation count | Graph implicit | Unlimited | Renewable | Low as is; pattern to copy |
| Reasoning Gym | 100+ synthetic domains | Per-generator parameters | n/a | Unlimited | Renewable | Low; pattern |
| TaskCraft | Agentic tool tasks | Depth and width extension | Chain of sub-tasks | ~36–41k | Renewable | Medium; pattern |
| INT / Lean-TCS generators | Synthetic theorems | Generator knobs | Proof steps implicit | Unlimited | Renewable | Medium; pattern |

## Open questions for the client

1. **Budget per rung: fixed or scaled?**
   - A fixed absolute budget makes "hardest task" partly an efficiency measure.
   - A budget scaled to the rung's reference cost separates the two measures.
   - Which matches the product claim?
2. **Partial credit or target only?** Do verified intermediate nodes count, or only the root? Partial credit is cheaper statistically. But a mechanism could farm easy leaves.
3. **Given or hidden intermediate results?** Given lemma or module statements test parallel execution and integration. Hidden ones test decomposition. Do we measure both, as separate ladders?
4. **Synthetic versus real.** Generated ladders are extendable and contamination-proof but may not predict product work. How many real anchor tasks are needed for credibility?
5. **Calibration panel.** Which reference systems define item difficulty, and do we accept that difficulty will be re-fitted as models change?
6. **Statistics and cost.** METR's intervals span orders of magnitude, and HAL's frontiers are mostly unresolved. How many seeds per rung can we afford, given that swarm experiments at METR cost about $500k?
7. **Wall-clock time.** Under a token budget, parallel teams win wall-clock time for free. Should wall-clock time be ranked separately or capped?
8. **Mixed models.** With mixed models, should the budget be in tokens or in dollars? These rank mechanisms differently once a cheap model plays some roles.

## Sources

- METR, Measuring AI ability to complete long tasks (TH1): https://metr.org/blog/2025-03-19-measuring-ai-ability-to-complete-long-tasks/ ; paper arXiv 2503.14499
- METR, Time Horizon 1.1 (Jan 2026): https://metr.org/blog/2026-1-29-time-horizon-1-1
- METR, Q4 2026 capability update (TH2, swarms): https://metr.org/blog/2026-11-20-q4-2026-capability-update/
- Epoch Capabilities Index methodology: https://epoch.ai/data/eci-documentation/methodology ; Rosetta Stone paper https://arxiv.org/abs/2512.00193
- Ge et al., Agent psychometrics (2026): https://arxiv.org/abs/2604.00594
- ATLAS adaptive testing: https://arxiv.org/abs/2511.04689
- CodeElo: https://arxiv.org/abs/2501.01257
- HAL: https://arxiv.org/abs/2510.11977 ; follow-up https://arxiv.org/abs/2611.21515
- Cost-of-Pass: https://arxiv.org/abs/2504.13359
- Wang et al., Reasoning in Token Economies (EMNLP 2024): https://arxiv.org/abs/2406.06461
- Tran & Kiela, single vs multi-agent at equal thinking budgets (2026): https://arxiv.org/abs/2604.02460
- BATS, budget-aware tool use: https://arxiv.org/abs/2511.17006
- Sinha et al., The Illusion of Diminishing Returns: https://arxiv.org/abs/2509.09677
- Large Language Monkeys (repeated sampling; from memory): https://arxiv.org/abs/2407.21787
- Seed-Prover: https://arxiv.org/abs/2507.23726
- Hilbert: https://arxiv.org/abs/2509.22819
- DeepSeek-Prover-V2 / ProverBench: https://arxiv.org/abs/2504.21801
- PutnamBench: https://trishullab.github.io/PutnamBench ; Aleph claim https://logicalintelligence.com/aleph-prover-final.html ; NEAR claim (secondary) https://cryptobriefing.com/near-ai-lean-agent-putnam-bench-111-dollars/
- FATE: https://arxiv.org/abs/2511.02872
- FormalMATH: https://arxiv.org/abs/2505.02735
- Lean Workbook: https://arxiv.org/abs/2406.03847
- ProofNet: https://arxiv.org/abs/2302.12433
- miniCTX: https://arxiv.org/abs/2408.03350 ; https://cmu-l3.github.io/minictx
- AutoformBench: https://arxiv.org/abs/2611.33165
- Vero: https://arxiv.org/abs/2608.13522
- VeriSoftBench: https://arxiv.org/abs/2602.18307
- LEGO-Prover: https://arxiv.org/abs/2310.00656
- LeanAgent: https://arxiv.org/abs/2410.06209
- DreamProver: https://arxiv.org/abs/2604.26311
- LeanMarathon: https://arxiv.org/abs/2606.05400
- Market-mediated multi-agent proving (snippet only): https://riyazahuja.com/assets/matp_writeup.pdf ; Choir (title only): https://arxiv.org/abs/2609.31903
- Commit0: https://arxiv.org/abs/2412.01769
- NL2Repo-Bench: https://arxiv.org/abs/2512.12730
- Zero2Repo: https://arxiv.org/abs/2609.38269
- MirrorCode: https://epoch.ai/mirrorcode
- ProjectEval (also DevBench count): https://arxiv.org/abs/2503.07010 ; ProjDevBench https://arxiv.org/abs/2602.01655
- CABRA: https://arxiv.org/abs/2610.10610
- Codoku: https://arxiv.org/abs/2609.34661
- DyVal: https://arxiv.org/abs/2309.17167
- GSM-∞: https://arxiv.org/abs/2502.05252
- Reasoning Gym: https://arxiv.org/abs/2505.24760 ; ReSyn https://arxiv.org/abs/2602.20117
- TaskCraft: https://arxiv.org/abs/2506.10055
- INT: https://arxiv.org/abs/2007.02924
- Lean meets theoretical computer science: https://arxiv.org/abs/2508.15878
- Faith and Fate (from memory): https://arxiv.org/abs/2305.18654
- Colleague's Lean sets: `/home/user/oso-research/lean/README.md`, `/home/user/oso-research/lean/reference-dag.md`, `/home/user/oso-research/docs/lean-experiment.md`
- Colleague's coding survey: `/home/user/oso-research/orchestration-bench/docs/benchmark-survey.md`
