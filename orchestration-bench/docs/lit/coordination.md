# How teams of agents split, share and coordinate work, and how they have been compared

*Literature strand for the benchmark design (goals-2). Problem Expert's researcher, 2026-12-14. Builds on `../benchmark-survey.md` (which benchmarks to run on); this note is about the mechanisms and how fairly they have been compared. Facts were checked on the web on this date from primary pages (arXiv abstracts or full text, lab blogs) unless marked "secondary" or "unverified".*

## The point

- **The baseline is the hard part, not the mechanism.** Once the single agent gets the *same* budget, or the budget is spent on repeated sampling with the verifier picking the winner, most published multi-agent gains shrink or vanish. An audit of 9 studies (PACE, Nov 2026) found that 53 of 123 "multi-agent beats single pass" contrasts become zero or negative against a sampled baseline. Debate does about as well as plain voting (Debate or Vote, NeurIPS 2025). LEGO-Prover's growing lemma library gave no gain once compute was matched (2025 case study). Our verifiable domains make **verifier-selected best-of-n** a cheap and very strong baseline. Every mechanism must beat both it and a single agent given the full budget.
- **Whether coordination helps depends on two things we can measure in advance: how far the task splits, and how much headroom the single agent leaves.** The largest controlled study (180, then 260 configurations, budgets matched) found that a central orchestrator gained up to +81% on tasks that split, that every multi-agent variant lost 39–70% on sequential tasks, and that gains vanished once the single agent scored above roughly 45%. That rule predicted the sign of the effect in 94% of held-out SWE-bench Verified and Terminal-Bench configurations. So **the difficulty ladder must also vary coupling**: how parallel the sub-result graph is and how long its critical path is. Hardness alone is not enough. The single-agent score should be reported at every rung.
- **The client's working idea, a graph of verifiable sub-results, is how the strongest current systems already work.** In math: sketch, then lemmas, then recursive repair (Draft–Sketch–Prove, DeepSeek-Prover-V2, Hilbert, Seed-Prover's lemma pool, Aristotle, LeanMarathon's "blueprint" DAG, Turing Agent, AND/OR search in LEVER). In code: the manager's dependency graph plus test-gated merges (CAID), and failing tests as units of work (the C-compiler run). The graph is a sound core abstraction for the coordination layer.
- **Sharing is not reuse; it has to be measured.** The LEGO-Prover case study found no evidence that the learned lemmas were ever used directly. The colleague's runs saw labs re-proposing lemmas already in the shared library in 13–15% of turns. The benchmark should log *which shared result appears in the final checked artifact* (provenance edges). Counting what was posted is not enough.
- **In coding, isolation plus merge-by-verifier is the mechanism that matters.** In CAID, removing worktree isolation dropped the multi-agent score *below* the single agent. Going from 4 to 8 engineers hurt. Parallelism did not cut wall-clock time, and cost was 1.7–4.3× the single agent's. In the 16-agent C compiler run, parallelism collapsed when all agents hit one coupled task (the Linux kernel build). It came back only once an oracle split that failure into independent ones. **How good the decomposition is** is the variable to watch.
- **Coordination overhead is where the tokens go, and the harness can swamp the mechanism.** Multi-agent token overhead runs from +58% (independent agents) to +515% (hybrid) over a single agent. Review loops took 59% of ChatDev's tokens. Accounting must count every call (manager, messages, re-reading shared context, cached versus fresh input), and the harness must be identical across mechanisms.
- **Obvious starting points (in this order):** (S0) a single agent with the whole budget; (S1) independent best-of-n with the verifier choosing; (S2) a manager with parallel workers in isolated workspaces, merging through the verifier; (S3) a shared verified-results pool with claim locks and no manager (stigmergy; the "shared library" setting). S3 is where OSO-type designs (credit flow-back, bounties) attach later as policies.
- **Model per role is a real lever, but mixing is not free.** Strong planner with cheap executors works in practice (DeepSeek-Prover-V2, AlphaEvolve, Cursor). But repeated samples from the single best model beat mixing in weaker models on several benchmarks (Self-MoA). Under mixed models, tokens are not comparable across agents, so **dollars at list price** probably has to be the binding budget unit, with tokens reported alongside.

## 1. Taxonomy of coordination mechanisms (simple to rich)

| # | Family | What is shared / how work is split | Examples | Starting point? |
|---|---|---|---|---|
| 0 | Single agent (tool loop) | Nothing; one context | ReAct/CodeAct loop, SWE-agent, OpenHands single agent; Agentless as a fixed pipeline with no agent loop | **Yes, baseline** |
| 0b | Single agent + self-reflection / self-repair | Own past failures | Reflexion-style loops; Lean-feedback repair (Seed-Prover, Hilbert) | Yes (a variant of 0) |
| 1 | Independent parallel sampling, verifier or vote selects | Nothing during the run; selection after | best-of-n / pass@k; self-consistency; "More agents is all you need"; Large Language Monkeys | **Yes, the budget-matched baseline** |
| 2 | Manager–workers / hierarchical decomposition | Manager writes the plan and dependency graph; workers get subtasks; results merged | CAID; Anthropic research system (lead plus subagents); Cursor planners/sub-planners/workers/judge; Gödel's Poetry supervisor | **Yes** |
| 3 | Pipeline of roles (waterfall SOPs) | Documents handed from role to role | MetaGPT, ChatDev, AgentCoder, MapCoder | No (strong on paper, weak against matched baselines) |
| 4 | Debate / critic–author pairs | Arguments, reviews | Multi-agent debate; generator–verifier–reviser (Aletheia); LeanMarathon's adversarial review | Cheap variant (author plus reviewer) only |
| 5 | Blackboard / shared memory | A common store that agents read and write; sometimes agents volunteer for posted requests | Hearsay-II (classic); LbMAS; Salemi et al. 2025 blackboard; PatchBoard (structured state updates) | **Yes, as the shared verified-results pool (S3)** |
| 6 | Stigmergy (coordination through the artefact) | The repo or library itself plus claim markers; no messages | 16-agent C compiler: lock files in `current_tasks/`, git as arbiter, no orchestrator | **Yes (S3), cheap and strong** |
| 7 | Shared skill / lemma libraries across attempts | Verified reusable pieces, persisting across tasks | LEGO-Prover, Seed-Prover lemma pool, LeanAgent, Voyager-style skill libraries | Later (cross-task persistence is a separate design question) |
| 8 | Markets / auctions / bounties | Tasks priced; agents bid or claim bounties | Contract Net (classic); Agent Exchange; IEMAS double auction | Later |
| 9 | Credit assignment schemes | Value flows to contributors (Shapley, difference rewards, OSO flow-back) | Shapley-Coop; OSO α flow-back | Later (a policy on 5–8) |
| 10 | Evolutionary / population search | A database of scored candidates; selection seeds new prompts | AlphaEvolve (fast model for breadth, strong model for depth), OpenEvolve, ShinkaEvolve | Later; natural for optimisation tasks, less for proofs |
| 11 | Automatically designed topologies | A search over graphs of agents, sometimes cost-aware | ADAS, AFlow, GPTSwarm, MaAS | Out of scope at first; a later "mechanism that designs mechanisms" |

Two axes cut across all families and should be parameters of the layer, not separate mechanisms: **synchrony** (rounds against asynchronous events) and **context policy** (what each agent sees of others' work: nothing, summaries, the full trace, or retrieval on demand). Cognition's "Don't build multi-agents" essay argues that parallel writers make conflicting implicit decisions unless full traces are shared. A follow-up (April 2026; seen only through secondary summaries, unverified) argues that "agents contribute intelligence, writes stay single-threaded" is what works.

## 2. Multi-agent and decomposition work in theorem proving

- **Draft–Sketch–Prove (ICLR 2023):** informal proof, then a formal sketch with gaps, then an automated prover closes the gaps. 20.9% → 39.3% on miniF2F (Isabelle). This is the template for the "lemma graph".
- **LEGO-Prover (ICLR 2024):** a prover plus an "evolver" around a growing library (22,532 skills; only 10.8% from the prover). Reported state of the art on miniF2F at the time. **Rebuttal (Berlot-Attwell et al., 2025):** no direct reuse of learned lemmas, evidence against "soft" reuse, and no advantage over plain prompting once compute is counted. This is the clearest warning that a shared library can look useful without being used.
- **DeepSeek-Prover-V2 (2025):** a large model writes a natural-language sketch plus Lean `sorry` subgoals, and a 7B prover solves the subgoals. Roles split by model size, used to make training data. 88.9% miniF2F-test, 49/658 PutnamBench.
- **Hilbert (Apple, NeurIPS 2025 workshop / ICLR 2026):** informal reasoner, Lean prover, verifier and retriever. If the prover fails, decompose into subgoals and recurse. 99.2% miniF2F, 462/660 PutnamBench (70%) with a frontier reasoner, but only 13.3% with an open reasoner. **Which model plays the decomposer dominates.**
- **Seed-Prover (ByteDance, 2025):** "lemma-style" whole proofs. Heavy mode fills a conjecture pool with thousands of candidates, proves them in light mode, and moves successes into a shared lemma pool. Budgets are tiered (light/medium/heavy): 201 → 331 of 657 PutnamBench from light to medium. Seed-Prover 1.5 reports 88% PutnamBench.
- **Aristotle (Harmonic, 2025):** Lean search plus a lemma-based informal pipeline (draft, split into lemmas, formalise, revise on feedback), with many parallel instances. 5/6 IMO 2025 formally. No cost reported.
- **AlphaProof (Nature, Nov 2025):** reports performance as a **curve over compute per problem**: formal-IMO 33.2% at 2 TPU-minutes, 43.7% at 12 TPU-hours, 53.9% at 50 TPU-days, 58.3% at 500 TPU-days (with test-time RL on generated variants). This is the best existing model for our measure (1), "hardest task reached at budget B".
- **LeanMarathon (June 2026):** four contract-scoped agents (construct, audit, prove, repair) around one blueprint Lean file that serves as the lemma DAG. First adversarial review fixes the statements, then parallel CI-gated rounds prove the leaves. 7/7 target theorems from four Erdős problems, 258 lemmas, 3 runs. No single-agent baseline or cost in the abstract.
- **Turing Agent (Nov 2026):** formalisation agents plus proof agents, with parallel verification and accumulated proof experience. Compared against Claude Code and Codex CLI as general harnesses, but no budget analysis in the abstract. One open TCS task needed about 100 verified auxiliary claims.
- **LEVER (Oct 2026):** cost-aware search over AND/OR proof graphs. Under matched budgets on PutnamBench, it solved 96% against 80% for a strong single-conversation agent, at 34% lower cost. **One of very few budget-matched "decomposition against single agent" results in proving.**
- **Gauss (Math Inc.) and Aletheia (DeepMind generator–verifier–reviser), 2025–26:** impressive single showcases (strong PNT formalised in about 3 weeks; open Erdős problems), with no controlled comparison or cost.
- **Budget comparability is poor in proving.** A 2026 survey (2607.07779) notes that budgets count runs, passes, search states or expansions, which cannot be converted to a common pass@N. Apollo reports "samples to a verified proof" because recursive decomposition has no fixed K. **Our benchmark has to impose one unit (tokens/dollars, plus verifier calls) on every mechanism.**
- I found **no clean multi-agent-against-single-agent comparison at equal budget in proving** except LEVER, and the colleague's own runs (shared library beat working alone with fixed budgets on QR; flow-back added nothing; money-follows-earnings hurt sharing setups).

## 3. Multi-agent work in coding

- **CAID (CMU, Mar 2026, built on the OpenHands SDK):** manager, dependency graph, engineers in separate git worktrees, merge, test verification. +14.7 points on **Commit0-Lite** (this answers the survey's open question: Lite was the main set) and +25.6 on PaperBench. Costs 1.7–4.3× the single agent's (e.g. Commit0-Lite with one Claude model: cost 1.9 → 8.1 units, runtime 693 s → 1,583 s). Doubling the single agent's iterations (100 → 200) gave little, but there is **no cost-matched single-agent baseline**. 2 → 4 engineers helped and 8 hurt (merge conflicts, manager tracking limits). Without hard isolation, PaperBench fell to 55.5%, under the single agent's 57.2%. In one run the manager never assigned the critical file: 8.7% against 34.3%.
- **Anthropic C compiler (Feb 2026):** 16 agents, about 2,000 sessions, about $20k, about 2B input and 140M output tokens, a 100k-line Rust compiler that builds Linux 6.9. **No orchestrator and no messages:** lock files, git sync, each agent picks "the next most obvious" problem. Also some fixed specialist roles (deduplication, performance, code quality, docs). Harness lessons: the verifier must be near perfect; keep logs short; agents start cold, so progress files matter.
- **Cursor, "Scaling long-running autonomous coding" (Jan 2026):** a flat peer setup did worse than roles. Planners (with sub-planners), workers that do not talk to each other, and a judge that ends each cycle with a fresh start against drift. Reports of hundreds of agents and a browser of more than 1M lines are secondary (unverified).
- **Anthropic research system (June 2025):** a lead with subagents beat a single strong agent by 90.2% on an internal eval. Token use alone explained 80% of the variance on BrowseComp (95% with tool calls and model). Multi-agent used about 15× chat tokens. **The gain is largely bought with tokens.** Anthropic also says coding is less parallelisable than research.
- **MetaGPT / ChatDev:** role pipelines. Their reported wins (e.g. a ChatDev quality score of 0.40 against MetaGPT's 0.15; the executability figures are secondary and unverified) are against weak baselines with no budget matching. Later work found review loops took about 59% of tokens.
- **Agentless (2024):** a fixed localise–repair–validate pipeline with no agent loop. 27.3% on SWE-bench Lite at $0.34 per issue, beating open agent frameworks of its time. **Structure can be simpler than an agent, not only richer.**
- **MSEval (July 2026):** 10 topologies on 10 from-scratch full-stack projects. Topology moves scores by more than 30 points and doubles wall-clock. Pipelines are best and heavy managerial oversight hurts. (The topology list, models and budget matching are not in the abstract; unverified.)
- **When it helps or hurts:** the scaling study and its Nature MI successor (above). "Why not both" (2025): the advantage of multi-agent over single-agent shrinks as models improve. Silo-Bench (ACL 2026): agents exchange information but fail to integrate it, and overhead grows with team size. "LM teams as distributed systems" (2026): team scaling follows distributed-computing laws depending on task structure.
- **Failure modes:** MAST (NeurIPS 2025): 14 modes in 3 groups (system design, inter-agent misalignment, task verification), 1,642 traces, 7 frameworks, κ = 0.88. Who&When (ICML 2025): the best automatic method finds the responsible agent 53.5% of the time and the decisive step only 14.2%. **Attribution needs structured logs; it cannot be recovered after the fact.**

## 4. Equal-budget comparisons

- **Matched, and multi-agent did not win on average:** the scaling study (mean 4,800 reasoning tokens per trial, matched; but the paper also cites 1.6–6.2× tokens "at matched performance", so its matching is internally unclear). Success per 1k tokens: single agent 67.7, independent 42.4, decentralised 23.9, centralised 21.5, hybrid 13.6. Tran & Kiela (Apr 2026): at equal thinking tokens, single agents match or beat multi-agent systems on multi-hop reasoning; multi-agent catches up only when a single context degrades. A critique notes that budgets were at most 10k tokens (an X post by S. Arora; secondary). PACE (Nov 2026): debate and mixture-of-agents fail to clear the equal-token self-consistency frontier on MMLU-Pro. LEGO-Prover case study: gains vanish at equal compute.
- **Matched, and the structured method won:** LEVER (decomposition search against a single conversation, PutnamBench: 96% against 80% at 34% less cost). Large Language Monkeys: five samples from a cheap model beat one sample from frontier models on SWE-bench Lite at over 3× lower cost. 15.9% → 56% with 250 samples (coverage; needs a verifier to select).
- **Not matched (most of the literature):** CAID, MetaGPT, ChatDev, the Anthropic research system, MSEval (unclear), the Lean multi-agent systems. "Stop overvaluing MAD" (2025): five debate methods often lose to CoT and self-consistency *despite* using more compute. Heterogeneous models help debate.
- **Implication:** the minimum fair baseline set is **S0 at full budget** and **S1, best-of-n with the verifier choosing, at the same budget**. For mixed-model mechanisms, add **S0 with the cheapest model at the same dollars** (Monkeys) and **S1 with the strongest model** (Self-MoA). Report score against budget as a curve (AlphaProof-style), not one point.

## 5. Classical theory worth borrowing

- **Coordination theory (Malone & Crowston 1994):** coordination is the management of dependencies: shared resources, producer–consumer (prerequisite), simultaneity, task–subtask. These map directly onto edges of the sub-result graph and give a vocabulary for task features.
- **Amdahl's law and the critical path:** speed-up is bounded by the serial part. The longest chain in the sub-result DAG bounds wall-clock gains and the width bounds useful parallelism. Both are computable task features for the ladder.
- **Brooks's law:** pairwise channels grow as n(n−1)/2 and newcomers need ramp-up. For agents, ramp-up is context loading (re-reading the repo or library), and it is paid in input tokens on every call. CAID's 8-engineer drop and Silo-Bench are the agent analogues.
- **Simon's near-decomposability and Conway's law:** a manager's split shapes the artefact. A bad split costs integration (CAID "coarse delegation"). Decomposition quality deserves its own measure.
- **Team theory (Marschak & Radner):** with a shared goal, the question is the *information structure*, not incentives. Our agents share a goal unless we give them private payoffs, so credit and markets matter only if agents act on them. The colleague found labs largely ignored flow-back.
- **Credit mechanism design:** Kleinberg & Oren (STOC 2011): credit proportional to true importance leads self-interested researchers to bad project choices, and deliberate misallocation can fix this. Shapley values and difference rewards (Wolpert & Tumer) are the standard tools. The colleague's "money follows earnings" runs fit the warning: concentration starved the others.
- **Blackboard (Hearsay-II), Contract Net (Smith 1980), stigmergy (Grassé):** old answers that map onto S3, auctions/bounties and lock-file claiming. They suggest the layer needs only a store, a claim protocol and a pricing hook to express all three.

## 6. What this implies for the coordination layer

Pluggable (each a small interface, swapped per mechanism):
1. **Agents / roles:** model, prompt, tools, context policy and budget share per role. A mechanism is a set of roles plus the rules below.
2. **Topology and messaging:** who may message whom (none, star, mesh, broadcast), sync rounds or async events, message size limits. Every message counts against the budget.
3. **Shared store of verified results:** typed entries (lemma statement plus proof, function plus tests passed), each admitted only by the verifier, with **provenance edges** ("used by"). Lookup by the harness without a model call (the colleague's lookup fix) is available equally to all mechanisms. Visibility policy (private, shared at once, delayed) is a parameter: this is OSO's β.
4. **Claims and allocation:** a lock or claim protocol (stigmergy), manager assignment, or a bounty/auction hook. A credit policy hook (none, Shapley, OSO α flow-back) reads the provenance graph.
5. **Workspaces and merge:** isolated workspaces per worker (git worktree; per-lemma Lean file) with merge gated by the verifier. Shared-workspace mode is available only as an explicit ablation.
6. **Verifier as a metered service:** test runs and Lean checks are counted (calls and CPU-seconds) and capped identically.
7. **Budget ledger:** per call, input (fresh or cached), output and reasoning tokens, dollars at list price, wall-clock under a declared concurrency cap. Hard stop at budget, identical stuck-agent rules.
8. **Logs for attribution:** every call, message and store write with agent, role and parent IDs, replayable. Tag failures with MAST codes; record for each final artefact which shared results it used and who made them.

Fixed (never per mechanism): task, tools, verifier, harness version, prices, stop rules.

## Main studies

| Study | Domain | Mechanisms compared | Budget-matched? | Main finding |
|---|---|---|---|---|
| Scaling agent systems (Kim et al. 2512.08296; Nature MI 2026) | Web, finance, planning, workplace; validated on SWE-bench V., Terminal-Bench | Single vs independent, centralised, decentralised, hybrid; 180/260 configs | Yes (reasoning tokens; some internal inconsistency) | +81% on splittable tasks, −39 to −70% on sequential ones; little gain above ~45% single-agent score; rule 94% accurate on validation |
| Tran & Kiela 2604.02460 | Multi-hop reasoning | Single vs several MAS | Yes (thinking tokens) | Single ≥ multi; multi helps only when one context degrades |
| PACE 2611.17610 | MMLU-Pro, Hidden Profile; audit of 9 studies | Debate, MoA vs self-consistency | Yes | 53/123 claimed gains vanish against sampled baselines |
| Debate or Vote 2508.17536 | 7 reasoning benchmarks | Debate vs voting only | Partly | Voting explains most of debate's gain |
| Stop overvaluing MAD 2502.08788 | 9 benchmarks | 5 debate methods vs CoT, self-consistency | No (MAD used more) | MAD often loses; mixed models help |
| Self-MoA 2502.00674 | AlpacaEval, MMLU, CRUX, MATH | Mixed-model MoA vs one-model MoA | Roughly | One strong model's samples beat mixing |
| Large Language Monkeys 2407.21787 | SWE-bench Lite, math | Repeated sampling vs single attempt | Yes (cost) | 15.9% → 56% coverage at 250 samples; cheap ×5 beats frontier ×1 |
| CAID 2603.21489 | Commit0-Lite, PaperBench | Single vs manager plus 2–8 isolated workers | No (1.7–4.3× cost) | +14.7 / +25.6; isolation essential; 8 workers worse than 4 |
| MSEval 2607.27877 | Full-stack builds | 10 topologies | Unclear | Topology moves scores >30 points, 2× time |
| C compiler (Anthropic 2026) | Rust compiler | 16 peers, lock files, no orchestrator | n/a (one run) | Works when failures are independent; collapses on one coupled task until an oracle splits it |
| Research system (Anthropic 2025) | Research/browsing | Lead plus subagents vs single | No (about 15× chat tokens) | +90%; tokens explain about 80% of variance |
| Agentless 2407.01489 | SWE-bench Lite | Fixed pipeline vs agent frameworks | Cost reported | Simpler won, at $0.34/issue |
| MAST 2503.13657 | 7 MAS frameworks | Failure analysis | n/a | 14 failure modes, 3 groups |
| Who&When 2505.00212 | MAS logs | Failure attribution methods | n/a | Agent 53.5%, step 14.2% accuracy |
| LEGO-Prover 2310.00656 + case study 2504.03048 | miniF2F (Isabelle) | Growing lemma library vs prompting | Case study: yes | Library not actually reused; gain vanishes at equal compute |
| Draft–Sketch–Prove 2210.12283 | miniF2F | Sketch-guided vs plain prover | No | 20.9% → 39.3% |
| Hilbert 2509.22819 | miniF2F, PutnamBench | Recursive decomposition, reasoner plus prover | No | 70% Putnam with a frontier reasoner, 13% with an open one |
| Seed-Prover 2507.23726 | PutnamBench, IMO | Lemma pool, conjecture pool; light/medium/heavy | Tiered budgets | 201 → 331/657 by tier |
| AlphaProof (Nature 2025) | Formal IMO | Search vs test-time RL | Curve over compute | 33% at 2 TPU-min → 58% at 500 TPU-days |
| LEVER 2610.11862 | PutnamBench | AND/OR decomposition search vs single conversation | Yes | 96% vs 80%, 34% cheaper |
| LeanMarathon 2606.05400 | Erdős formalisation | 4 roles around a blueprint DAG | No | 7/7 theorems, 258 lemmas |
| Colleague's runs (`docs/findings.md`) | Lean QR, small SQL | Alone vs shared library vs OSO flow-back | Yes (fixed $) | Sharing beat alone (+1.6 of 14); flow-back added nothing |

## Open questions for the client

1. **Binding budget unit.** With mixed models, tokens are not comparable. Bind on dollars at list price and report tokens, or bind on tokens per model?
2. **Do verifier calls count?** Lean checks and test runs cost compute; a mechanism that verifies more often should pay for it.
3. **Wall-clock under what concurrency?** Without a declared cap on parallel calls, parallel designs win on time by definition (and CAID shows they may not even then).
4. **Is the sub-result graph given or discovered?** If lemma statements and function signatures are given, we test scheduling and sharing. If not, we test decomposition, which the literature says is where most of the gain or loss lies (Hilbert, CAID's missed file, the C compiler's kernel stall). Probably both, as separate tracks.
5. **Should the ladder vary coupling (DAG width and critical path) separately from difficulty?** The evidence says the answer to "does coordination help?" flips with it.
6. **Persistence across tasks.** May a mechanism keep a library between tasks (LEGO-Prover, Seed-Prover), or does every task start cold?
7. **Self-interested agents.** OSO-type credit only matters if agents act on incentives. Do we want mechanisms where agents have private payoffs, or a cooperative team with credit used only as an allocation signal?
8. **Statistical bar.** How many runs per cell, given HAL's finding that close results cannot be separated on small task sets?

## Could not verify

Cursor's agent counts and line counts (secondary). The 15× token figure (in Anthropic's news post, not found in the engineering post). ChatDev/MetaGPT executability percentages. MSEval's topology list, models and budget matching. LbMAS's token-saving claim. Cognition's April 2026 follow-up wording. Gauss misformalisation reports (Lean Zulip only). The critique of Tran & Kiela (social media). Whether Turing Agent's comparison with general harnesses was budget-matched. LEVER's budget unit (abstract says "matched budgets" only).

## Sources

- Scaling agent systems: https://arxiv.org/abs/2512.08296 ; https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work/ ; Nature MI version: https://ubicomplab.cs.washington.edu/publications/Zhihan_NatureMI2026/
- Tran & Kiela, equal thinking budgets: https://arxiv.org/abs/2604.02460
- PACE: https://arxiv.org/abs/2611.17610
- Debate or Vote: https://arxiv.org/abs/2508.17536
- Stop overvaluing MAD: https://arxiv.org/abs/2502.08788
- Self-MoA: https://arxiv.org/abs/2502.00674
- Large Language Monkeys: https://arxiv.org/abs/2407.21787
- Single or multi-agent, why not both: https://arxiv.org/abs/2505.18286
- CAID: https://arxiv.org/abs/2603.21489 (full text https://arxiv.org/html/2603.21489v2)
- MSEval: https://arxiv.org/abs/2607.27877
- Anthropic C compiler: https://www.anthropic.com/engineering/building-c-compiler
- Anthropic research system: https://www.anthropic.com/engineering/multi-agent-research-system
- Cursor: https://cursor.com/blog/scaling-agents
- Cognition: https://cognition.ai/blog/dont-build-multi-agents
- Agentless: https://arxiv.org/abs/2407.01489
- ChatDev: https://arxiv.org/abs/2307.07924 ; MetaGPT: https://arxiv.org/abs/2308.00352 ; token use: https://arxiv.org/abs/2601.14470
- MAST: https://arxiv.org/abs/2503.13657 ; Who&When: https://arxiv.org/abs/2505.00212
- Silo-Bench: https://arxiv.org/abs/2603.01045 ; LM teams as distributed systems: https://arxiv.org/abs/2603.12229
- Blackboard: https://arxiv.org/abs/2510.01285 ; https://arxiv.org/abs/2507.01701 ; PatchBoard https://arxiv.org/abs/2605.29313
- Markets and credit: Shapley-Coop https://arxiv.org/abs/2506.07388 ; Agent Exchange https://arxiv.org/abs/2507.03904 ; IEMAS https://arxiv.org/abs/2603.17302
- AlphaEvolve: https://arxiv.org/abs/2506.13131 ; https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/
- Draft–Sketch–Prove: https://arxiv.org/abs/2210.12283
- LEGO-Prover: https://arxiv.org/abs/2310.00656 ; case study: https://arxiv.org/abs/2504.03048
- DeepSeek-Prover-V2: https://arxiv.org/abs/2504.21801
- Hilbert: https://arxiv.org/abs/2509.22819
- Seed-Prover: https://arxiv.org/abs/2507.23726 ; 1.5: https://arxiv.org/abs/2512.17260
- Aristotle: https://arxiv.org/abs/2510.01346
- AlphaProof: https://www.nature.com/articles/s41586-025-09833-y
- LEVER: https://arxiv.org/abs/2610.11862 ; Apollo: https://arxiv.org/abs/2505.05758 ; formal-math survey: https://arxiv.org/abs/2607.07779
- LeanMarathon: https://arxiv.org/abs/2606.05400 ; Turing Agent: https://arxiv.org/abs/2611.21299 ; Gödel's Poetry: https://arxiv.org/abs/2512.14252 ; Prover Agent: https://arxiv.org/abs/2506.19923
- Gauss: https://math-inc.github.io/strongpnt ; Zulip: https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/Math.2C.20Inc.2C.20and.20Gauss.20discussion.html
- Aletheia: https://arxiv.org/abs/2602.10177
- Kleinberg & Oren, credit: https://doi.org/10.1145/1993636.1993707
- Classical (not re-checked, standard references): Malone & Crowston, "The interdisciplinary study of coordination", ACM Computing Surveys 1994; Brooks, *The Mythical Man-Month* 1975; Marschak & Radner, *Economic Theory of Teams* 1972; Smith, "The Contract Net Protocol", IEEE Trans. Computers 1980; Erman et al., "The Hearsay-II speech-understanding system", ACM Computing Surveys 1980; Wolpert & Tumer, "Optimal payoff functions for members of collectives", 2001.
- Colleague's results (reference only): `docs/findings.md` at the repo root.
