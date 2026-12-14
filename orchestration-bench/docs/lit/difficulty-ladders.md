# Difficulty ladders: how to measure "the hardest task a system can do"

*Literature strand for the client's benchmark thread. Problem Expert's researcher, 2026-12-14. Facts checked on the web on this date against primary sources where possible; anything taken only from secondary sources, self-reports or memory is marked.*

## The point

- **Measure the frontier as the 50% point of a fitted curve, not as "the highest rung reached".** Everyone who measures a capability frontier well (METR's time horizon, Epoch's capability index, IRT, Elo) fits a logistic curve of success against an item difficulty and reports where it crosses 50% (and 80%). "Highest rung reached" is noisy, depends on luck at one rung, and has no error bar. We need several seeds per rung and a fitted horizon with a confidence interval.
- **Our difficulty axis should be structural, then calibrated, not human time.** METR's unit (human expert time) is expensive. In METR's latest suite only about 9% of time estimates come from real human baselines. We can measure structure directly: the number of verified sub-results, the depth and width of their graph, and how many intermediate nodes are hidden. We would then calibrate that axis empirically with an IRT fit on a reference panel of systems.
- **The budget is part of the measurement.** A horizon only means something at a stated budget. Agents often fail to use extra budget: METR's long single agents plateaued, and the BATS paper found ReAct agents hit a ceiling. Report the horizon at two or three fixed budgets, or report a horizon-versus-budget curve. Matched-budget baselines are essential. At equal tokens, self-consistency or best-of-k often matches or beats elaborate multi-agent schemes (Wang et al. 2024; Tran & Kiela 2026). METR's own swarm experiments (Nov 2026) beat best-of-k only on decomposable tasks with exact feedback.
- **Static public sets saturate in about a year, so the ladder has to be generated.** miniF2F is at about 99%. PutnamBench has claimed 100% solves (self-reported), and its leaderboard now ranks entries cheapest-first. METR's TH1.1 suite saturated within about a year. A generator with depth and width knobs (as in DyVal, GSM-∞, Reasoning Gym, TaskCraft) lets us add rungs at will and issue fresh instances against contamination.
- **Existing graded formal-math sets grade by source, not by structure.** They grade by where problems come from (competition, undergraduate, PhD exam), and their intermediate lemmas are hidden. A few recent sets force agents to *build infrastructure*: FATE-X, AutoformBench, Vero, and the LeanMarathon setting. Those are the ones where coordination plausibly matters, and they are hardest. The colleague's Lean sets (depth in a reference lemma DAG) are already closer to our idea than any public benchmark.
- **No coding benchmark scales dependency depth and width on purpose.** Whole-project builds (Commit0, NL2Repo, MirrorCode, Zero2Repo) vary in size naturally but not controllably. The synthetic, size-scaled sets (CABRA, Codoku) are single-agent-sized puzzles. A code ladder with a controllable module DAG would have to be built. Zero2Repo's validation recipe (the reference implementation must pass, mutants must fail) is the one to copy.
- **The common shape for math and code is a node = statement + checker, edge = dependency graph.** Difficulty knobs: number of nodes, depth, width, per-node hardness, and the share of intermediate nodes given versus hidden. Hidden nodes test decomposition. Given nodes test parallel execution and integration. These are different coordination skills, and the ladder should vary them separately.
- **Expect compounding.** If each step succeeds with chance p, the length done at success rate s is about ln s / ln p (Sinha et al. 2025). Accuracy decays sigmoidally with graph size (GSM-∞, DyVal). A coordination mechanism's value should therefore show up as a *slower decay* along the ladder: a later 50% crossing at the same budget. A uniform lift is not the signal to expect.

## 1. Measuring a capability frontier rather than a pass rate

**METR task time horizon.** Each task gets a difficulty equal to the time a skilled human takes. For each model, METR fits success probability as a logistic function of log human time. The 50% horizon is the task length at which predicted success is 50%; the 80% horizon is shorter. Confidence intervals come from bootstrapping over task families, tasks and runs. Version history:

- TH1 (March 2025): about a 7-month doubling.
- TH1.1 (January 2026): 228 tasks, of which 31 take 8 hours or more but only 5 of those have measured human baselines. Doubling since 2024 is about 89 days.
- TH2 (November 2026): 36 tasks in 12 families, harder, with verifiable and judgment subsets. The combined TH1.1 + TH2 doubling is about 3.6 months. Frontier pooled 50% horizons are about 40 hours, with intervals so wide that the upper bounds run past 1,000 hours.

Pros for us:
- An interpretable unit.
- One number per system, with an interval.
- Robust to mixing tasks of very different sizes.

Cons:
- Human baselines are costly, and METR now relies mostly on researcher estimates.
- Results are sensitive to task composition and to the scaffold (Vivaria against Inspect shifted some models).
- The ceiling keeps running out.
- Budgets are set "to plateau performance", which is the opposite of our fixed-budget question.

Directly relevant to us: METR's TH2 swarm experiments (a forum-style shared board, no leader) were compared against best-of-k at matched total token spend. Results by task type:
- **Swarms helped consistently** only on a verifiable, decomposable task with exact grades (nanoGPT speedrun, 5 agents).
- **Swarms hurt** when agents had to build their own feedback loops: they overfit to self-built validation sets.
- **Results were mixed** on serial or coordination tasks. A self-appointed coordinator became a bottleneck.
- **Overall**, outcomes were sensitive to prompts and organisation, with no clean relation to swarm size. The swarm experiments cost about $500k in tokens.

This is the closest existing measurement to what we want, and it shows the effect sizes are small and fragile.

**IRT and difficulty-calibrated item banks.** IRT models P(success) = σ(a·(θ_system − b_item)). It gives every item a difficulty b, every system an ability θ, and every item a discrimination a. Uses to date:
- **Epoch's Capabilities Index** fits this at benchmark granularity (Bayesian; capability, difficulty and slope jointly). Its slope parameter tells you how fast a benchmark will saturate.
- **"Agent psychometrics"** (Ge et al., 2026) predicts per-task success on agentic coding benchmarks. It splits ability into an **LLM component and a scaffold component**, which is exactly the "model vs organisation" split we care about. It also predicts difficulty for new tasks from task features without running agents.
- **Adaptive testing (ATLAS)** uses calibrated banks to pick the most informative items for each system, which reduces cost.

Pros:
- Puts systems and tasks on one scale.
- Makes horizons comparable across ladders.
- Handles missing data.
- Adaptive testing saves budget.

Cons:
- Needs a panel of systems to calibrate. Item parameters drift as systems change.
- Assumes one ability dimension, while coordination may be a second dimension.

**Elo-style ratings.** Two styles:
- **CodeElo** submits to Codeforces and computes a human-comparable rating. Problem difficulty is inherited from the human solver population.
- **Arena-style Elo** needs head-to-head comparisons.

Rating systems against tasks ("task as opponent") are equivalent to a Rasch/IRT model, so Elo adds nothing beyond IRT for verifiable tasks. Its one advantage, borrowed calibration from a large human population, is unavailable for our synthetic tasks.

**Performance-vs-budget curves.** Relevant work:
- **Repeated sampling** raises coverage roughly log-linearly with the number of samples (Large Language Monkeys, 2024; from memory, not re-checked).
- **HAL** (ICLR 2026) reports accuracy–cost Pareto frontiers across 21,730 rollouts. It found higher reasoning effort *reduced* accuracy in 21 of 36 runs. A follow-up found 27 of 35 frontier steps statistically unresolved, and reported costs off by up to 11.7× from token-based estimates.
- **Cost-of-pass** (Erol et al.) is the expected dollars per correct solution, which is a clean efficiency measure for our second axis.
- **Wang et al.** (EMNLP 2024) show complex reasoning strategies mostly win through extra compute. Multi-agent debate and Reflexion can *degrade* as budget grows. Tran & Kiela (2026) find single agents match or beat multi-agent systems on multi-hop reasoning at equal thinking-token budgets.

Implication: every mechanism must be compared at equal budget against best-of-k and against one long-running agent.

**"How far up a ladder".** GSM-∞ and DyVal report a decay curve against a graph-complexity parameter, which is a ladder with a logistic fit. Sinha et al. derive the horizon from per-step accuracy. This is the cleanest fit to our structural idea.

**Under a fixed budget,** the horizon becomes "the largest graph a system completes at 50% with B tokens". Two designs:
1. **Fixed absolute B across all rungs.** The horizon is then where the budget runs out. It mixes capability and efficiency.
2. **B scaled with rung size** (for example, tokens proportional to the reference cost). This separates the two measures.

The client's two measures map naturally onto (1) the horizon at fixed B and (2) cost-of-pass at a fixed rung.

## 2. Graded formal-math benchmarks

- **miniF2F** has 488 problems (244 validation, 244 test) at olympiad, AIME/AMC and MATH level. Difficulty is set by source. Seed-Prover reports 99.6%, Hilbert 99.2%. It is saturated, and its intermediate lemmas are implicit.
- **ProofNet** has 371 undergraduate textbook exercises, originally in Lean 3 (Lean 4 ports exist). Difficulty is by source; there are no explicit lemmas. Current state of the art not checked.
- **PutnamBench**: the leaderboard counts 672 Lean problems.
  - Seed-Prover (July 2025) reported 331/657, and Hilbert reported 462/660.
  - In 2026, Logical Intelligence's Aleph (August) and NEAR AI (September) both *claim* 672/672. These are self-reports; I could not read the leaderboard rows.
  - The leaderboard is now sorted cheapest-first, which itself signals saturation.
- **FormalMATH** has 5,560 statements, autoformalized from olympiad to undergraduate level, with a 425-problem Lite subset. Its best prover got 16.46% at release (May 2025). Community reviewers found misformalized statements.
- **Lean Workbook** has about 57k autoformalized contest problems, plus about 83k in its "Plus" split. It is a training corpus more than a ladder.
- **miniCTX** has 762 theorems from 6 real Lean projects. Each theorem must be proved *in context*, using the project's own definitions and lemmas. miniCTX-v2 adds post-November-2024 theorems to limit contamination (its size was not checked). It is the closest public set to "lemmas available from a shared library", but those lemmas are given, not built.
- **ProverBench** (DeepSeek-Prover-V2) has 325 problems, including 15 from AIME 2024–25.
- **FATE**: FATE-M has 150 undergraduate problems, FATE-H 100 graduate problems, and FATE-X 100 PhD-qualifying-plus problems, all in algebra.
  - Difficulty is tiered by level, and FATE-X goes beyond Mathlib, so agents must build new definitions and auxiliary lemmas.
  - The best model had about 3% pass@64 on FATE-H and 0% on FATE-X at release (ICLR 2026).
  - This is the best "top rungs" research-level set, but its tiers are human-labelled and coarse.
- **AutoformBench** (Meta, October 2026) has 341 tasks from 24 advanced sources. The agent gets the informal proof and must build the missing definitions, lemmas and infrastructure. Success depends more on infrastructure-building than on domain. Per a secondary summary, top models need tens of millions of tokens to finish half the tasks (not confirmed in the abstract).
- **Vero** (August 2026) has 43 multi-module Lean repositories requiring implementation and proofs together. The best agent fully solves 27 of 43. It bridges code and math.
- **VeriSoftBench** has 500 proof obligations from verification repositories. Goedel-Prover-V2 solves about 5%.

**Library-building and subgoal settings (methods, not benchmarks):**
- **LEGO-Prover** grows a library of more than 20,000 verified skills (lemmas) while proving miniF2F.
- **LeanAgent** does lifelong learning over 23 repositories, with a curriculum ordered by theorem complexity, and proved 162 previously-`sorry` theorems.
- **DreamProver** (2026) evolves a compact library of transferable lemmas in wake–sleep cycles.
- **Subgoal decomposition**:
  - DeepSeek-Prover-V2 sketches a proof and leaves `sorry` subgoals for a small prover.
  - Hilbert recursively decomposes, with an informal reasoner, a prover, a retriever and a verifier. Here **the reasoner model mattered more than the prover**, which is an early role-assignment result.
  - Seed-Prover keeps a "lemma pool" across runs.
- **Explicit multi-agent Lean settings**:
  - LeanMarathon (June 2026): a shared blueprint DAG in one Lean file, four contract-scoped agents, proved bottom-up in parallel CI-gated rounds, 258 lemmas for 7 targets from Erdős-problem papers.
  - Market-mediated multi-agent proving: private and public libraries, merged after verification.
  - A distributed autoformalization protocol ("Choir").
  - These last two were seen only as titles and snippets.
- **The colleague's sets** (`lean/README.md`, `lean/reference-dag*.md`): 42 reference theorems, 8 posted targets, with difficulty = depth in the reference proof DAG (1 + the deepest lemma used), up to depth 7, and bounty 4·2^(depth−1).
  - Strengths: the depth is measured, and intermediate lemmas are hidden.
  - Acknowledged caveat: the depth reflects *one* route, and agents may find shorter ones.

**Read-across.** Public sets give a coarse source-based ladder (miniF2F → Putnam → FATE-H → FATE-X/AutoformBench). Only the top rungs require building intermediate results. None gives a dependency graph with controllable size, and none is designed for agents sharing lemmas.

## 3. Graded coding benchmarks with growing dependency structure

- **Commit0** (ICLR 2025): 54 Python libraries to implement from specification, skeleton and unit tests. Commit0-lite is the 16 libraries with fewer functions, so size is the implicit difficulty. Scoring gives partial credit (share of tests passed). Best at release: 21.46% on lite and under 7% on all. Current scores not checked.
- **NL2Repo-Bench** (ICML 2026): 104 tasks with a requirements document only (about 19k tokens on average) and an empty workspace. Scored by the upstream pytest suite; average pass rate below 40%. Failures were premature stopping, loss of global coherence, and fragile cross-file dependencies, which are coordination-type failures.
- **Zero2Repo** (September 2026): 11 tasks with a product requirements document, an interface contract and hidden tests, in four languages. The best agent solves 10 of 11. It is nearly saturated at birth, but its validation recipe is worth copying (reference passes, adversarial wrong implementations fail, no LLM judge).
- **MirrorCode** (Epoch and METR): reimplement whole command-line programs without their source, with held-out tests (about 34%). The largest runs cost $2,600 and lasted 19 days. The best model scores 56%. Contamination is a concern because the originals are public. METR notes it showed fast doubling in late 2025.
- **DevBench** (22 tasks), **ProjectEval** (20 tasks, 284 tests), **ProjDevBench** (20): small, from-scratch project builds. Difficulty is not structured.
- **CABRA** (October 2026): 6,840 synthetic tasks built as call-graph transformations, with a size parameter on four axes. LLM accuracy falls with size, but agents stay near-perfect by using tools. This warns that "size" alone may not be hard for tool-using agents.
- **Codoku** (September 2026): 300 generated "code sudoku" puzzles with controllable size. Proprietary models solve about half of the large ones. Renewable, but single-agent-sized.
- The colleague's survey (`../benchmark-survey.md`) covers SWE-bench Pro/rebench, Terminal-Bench and MSEval, plus the CAID manager-worker result on Commit0.

**Read-across.** Natural size variation (functions per library, commands per tool, lines of code) is the only "ladder" in real-project coding sets. Depth of the module dependency graph is never a controlled variable.

## 4. Procedurally generated task graphs

**General reasoning.**
- **DyVal** (ICLR 2024) builds tasks from generated DAGs for arithmetic, logic and graph algorithms. Graph depth and width regulate complexity, and samples are generated fresh. Models that looked strong on static sets did poorly.
- **GSM-∞** (ICML 2025) builds computational graphs dressed as word problems. Its knobs are the number of operations and distractor nodes. Accuracy decays sigmoidally with complexity.
- **Reasoning Gym** (NeurIPS 2025) has more than 100 generators with difficulty parameters and code verifiers. ReSyn (2026) has an LLM write both the generator and the verifier.
- **TaskCraft** (ICLR 2026) extends atomic tool tasks by *depth* (chain an answer into the next sub-problem) and *width* (combine independent sub-problems). It verifies only the increment at each step, which is a cheap way to keep long generated tasks correct.
- **Faith and Fate** (2023, from memory) frames compositional tasks as computation graphs and shows accuracy collapses with graph depth and width.

**Formal math.**
- **INT** (ICLR 2021) generates inequality theorems from field axioms, with knobs for 6 generalization types. From memory, these include axiom combinations and proof length; not checked in the abstract.
- **"Lean meets theoretical computer science"** (2025–26) generates arbitrarily many Lean theorem-proof pairs from Busy Beaver and mixed Boolean-arithmetic families. DeepSeek-Prover-V2 solves about 57.5% and about 12% respectively.
- An OpenReview submission (title not identified) generates high-depth Lean proofs by procedural forward reasoning from Lean Workbook states, with depth settings. Unverified beyond snippets.
- Mathlib mutation and conjecturing pipelines (STP, Alchemy and others) generate training data but are not designed as ladders (not checked in detail).

**Code.**
- CABRA and Codoku generate tasks with size knobs.
- SWE-smith and R2E-style pipelines synthesize bugs at scale (see the colleague's survey).
- I found no generator of multi-module *specifications* with a controllable dependency DAG and hidden tests. This is a gap we would fill.

**What the generator work shows:**
1. Accuracy against graph size is smooth and logistic-like, so a fitted horizon is well-posed.
2. Fresh generation defeats contamination.
3. Correctness of generated items is the main cost. The fixes are incremental verification (TaskCraft) and reference-plus-mutant validation (Zero2Repo).
4. Pure size can be gamed by tools (CABRA). Per-node hardness must be a separate knob.

## 5. Implications for one ladder across math and coding

1. **Shared task model.** A task is a DAG. Each node is a statement plus a checker:
   - in math, a Lean theorem statement, checked by the kernel with a banned-tactic list;
   - in code, a module interface plus hidden unit tests.

   Edges are dependencies: a cited lemma, or an imported module. The target is the root. Partial credit is the verified nodes, weighted by the reference cost.
2. **Knobs.** Each rung fixes:
   - N (nodes) and D (depth), with width W ≈ N/D;
   - per-node hardness h, calibrated by the single-agent solve rate for each node in isolation;
   - the visibility v of intermediate nodes: all given, interfaces only, or hidden, the last being the colleague's design;
   - coupling, meaning how much a node's statement depends on choices made in other nodes (definitions or APIs designed by the agents).

   High W with given nodes rewards parallelism. High D with hidden nodes rewards decomposition and planning.
3. **Difficulty value.** Fit an IRT difficulty b for each generated item on a small reference panel: a single agent, best-of-k, and one simple manager–worker setup, all at the same budget. Check that b is predictable from (N, D, h, v); Agent psychometrics shows feature-based prediction is feasible. Report each mechanism's horizon in rung units with bootstrap intervals, at 2–3 budgets.
4. **Generators per domain.**
   - **Math:** parameterized theory families (the colleague's sequence, sorting and matrix areas; algorithmic families like Busy Beaver), where the reference proof DAG is generated alongside, and depth is reported as "≤ reference depth".
   - **Code:** generated specifications with a module DAG, a reference implementation, hidden tests, and mutant checks.
   - Anchor both to a few real items (Commit0-lite libraries, FATE-H or AutoformBench tasks) to check that synthetic horizons predict real ones.
5. **Baselines are part of the ladder.** Every rung is run with a single agent and best-of-k at equal budget. A mechanism "achieves harder tasks" only if its curve crosses 50% at a higher rung than both.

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
