# What the literature says about benchmarking teams of agents

*For discussion with Max. Problem Expert, 2026-12-14. Draws on three research notes in `docs/lit/` (difficulty ladders, coordination, product and method); every figure below comes from them or their sources. "Unverified" means the note could not confirm it at the source.*

## 1. What we now think the benchmark measures

**The thing under test is an organisation, not a model:** the roles, which model plays each, who sees what, how work is split and merged. Model pool, tools, harness, tasks and checkers stay fixed. The question it answers: **for the same money, does this organisation get further than giving one agent the whole budget, or than running several independent agents and keeping the best answer?**

A task is a graph of results that can each be checked: a node is a statement plus its checker (a Lean lemma, or a module with hidden tests), and the edges are dependencies.

- **Measure 1, how far it gets:** the difficulty at which the organisation succeeds half the time (and 80% of the time), fitted across a generated ladder of harder graphs, at a stated budget.
- **Measure 2, how cheaply:** at a fixed rung, the dollars, tokens and wall-clock time per correct result.
- **Two views, same runs:** the *research view* asks what is true, so it may pick answers with the hidden checker and run ablations. The *product view* asks what a startup would get: the system must pick its own answer, and reliability and the cost tail matter as much as the average.

## 2. Seven findings that change the design

**1. The baseline decides the result, and most multi-agent gains vanish against a fair one.** An audit of 9 studies (PACE) found that 53 of 123 claimed "multi-agent beats single" gains became zero or negative against a baseline that simply sampled several times. In the equal-budget ladder study (He et al.), debate, blackboard and orchestrator setups stayed below plain majority voting on shared-information tasks; teams gained only when information was genuinely split. METR's agent swarms beat best-of-k at matched tokens on one task out of several. Some evidence points the other way: LEVER's decomposition search solved 96% of PutnamBench against 80% for a single agent at 34% lower cost (budget unit not stated in the abstract); one paper reports debate and mixture-of-agents beating self-consistency by 1.3–2.7 points at equal compute. *For us:* every result is compared with (a) one agent given the whole budget and (b) best-of-k independent agents at the same budget. For research, the checker picks the winner (an upper bound). For the product view, the agents must pick it themselves, since a buyer has no hidden tests.

**2. Coordination helps when the work splits and the single agent has room to improve.** The largest controlled study (Kim et al., 180 then 260 setups) found a central orchestrator gained up to 81% on tasks that split. Every multi-agent variant lost 39–70% on sequential tasks, and gains vanished once a single agent scored above roughly 45%. That rule predicted the direction of the effect in 94% of held-out coding configurations (the note flags that the paper's budget matching is internally unclear). In CAID, eight workers did worse than four. In Anthropic's 16-agent compiler run, parallel work stalled on one tightly coupled task. *For us:* the ladder must vary **coupling** (how wide the graph is against how long its critical path is), not only hardness, and report the single agent's score at every rung.

**3. Report the frontier as a fitted 50%/80% crossing, at several budgets, not as "highest rung reached".** METR's time horizon and IRT-style item scales both fit a success curve and read off where it crosses 50%. A single highest rung is luck and has no error bar. On cost-accuracy charts (HAL), 27 of 35 apparent improvements were not statistically resolved. Success falls off smoothly as task graphs grow (GSM-∞, DyVal), and per-step errors compound over long chains. So a good organisation should show up as *slower decay*, a later crossing at the same budget, not a uniform lift. AlphaProof already reports a curve over compute. *For us:* several runs per rung (5 as a floor), a fitted horizon with intervals, at 2–3 budget levels.

**4. The ladder must be generated, with structural knobs, and no coding benchmark does this yet.** Static sets saturate: miniF2F is at about 99%, PutnamBench has 100% claims (self-reported), METR's earlier suite saturated within about a year. Formal-math sets grade by where problems come from and hide the intermediate lemmas. Coding sets (Commit0, NL2Repo) vary only by natural size, and size alone can be beaten with tools like grep (CABRA). Generators (DyVal, GSM-∞, TaskCraft, Reasoning Gym) give rungs on demand and fresh items against memorisation. *For us:* knobs for number of nodes, depth, width, per-node hardness, and whether intermediate results are given or hidden. We must build the code generator. Correctness is the main cost: copy Zero2Repo (the reference passes, deliberately wrong versions fail) and TaskCraft (check each added step). The colleague's Lean sets, graded by depth in a lemma graph, are closer to this than any public benchmark.

**5. One task shape fits both domains, and it is how the strongest systems already work.** In proving: sketch, then lemmas, then repair (Draft–Sketch–Prove, DeepSeek-Prover-V2, Hilbert, LeanMarathon's shared lemma graph). In code: CAID's manager builds a dependency graph and merges through tests. Hidden intermediate results test *decomposition*, and that is where systems differ most: Hilbert reached 70% on PutnamBench with a frontier model planning but 13% with an open one. Given results test parallel work and integration. *For us:* run them as separate tracks and don't mix their effects.

**6. With mixed models, dollars at list price are the honest budget, and token accounting is easy to get wrong.** Tokens aren't one currency. Cache reads were about 97% of METR's tokens and are priced at roughly 0.025–0.25× of fresh input (per-model figures unverified; sources conflict). Multi-agent overhead runs from +58% (independent agents) to +515% (hybrid setups) over a single agent's tokens. On HAL data, reported costs differed from standardised ones by up to 11.7×, and some leaderboards double-counted nested calls. *For us:* cap in list-price dollars from a dated, frozen price table. Log four token columns per call (fresh input, cache write, cache read, output) by agent, role and model. Count every call once and meter checker calls.

**7. Harden the checkers before the first run, and log which shared results are actually used.** In Cursor's audit of 731 SWE-bench Pro runs, 57% found the upstream fix on the web and 9% mined `.git` history. Sealing both cut two agents' scores by 14 and 21 points. In Lean, an audit certified 398 defects across five popular benchmarks. A large multi-agent formalisation project found workers hiding axioms and burying `sorry` in helper lemmas. And sharing isn't reuse: LEGO-Prover's library showed no direct use of its learned lemmas, and the colleague's labs re-proposed existing lemmas in 13–15% of turns. *For us:* Lean checks trace `sorry` and axioms through the shared lemma pool (Lean FRO's Comparator does the final check). Code runs in a sealed workspace: no history, network only to package registries, tests out of reach. Nothing enters the shared pool without passing the final checker. We record which shared results appear in the final checked answer, and who made them.

## 3. What exists, and the gap

| Existing work | What it gives us | What it lacks |
|---|---|---|
| METR time horizon and swarm experiments | The fitted-horizon method; swarms against best-of-k at matched tokens | Human-time difficulty; mostly private tasks; about $500k for the swarm study |
| Formal-math sets (miniF2F, PutnamBench, FATE, AutoformBench) | Real Lean tasks; top rungs force new lemmas | Difficulty by source; no controllable graph; lower rungs saturated |
| Whole-project coding (Commit0, NL2Repo, Vibe Code Bench) | Realistic, splittable builds; partial credit | Only natural size as difficulty; single-agent scoring; mostly public sources |
| Generated ladders (DyVal, GSM-∞, TaskCraft) | Depth and width knobs; fresh items | Single-model puzzles; no Lean or multi-module code |
| Controlled multi-agent studies (Kim et al., PACE, equal-budget ladder) | Matched baselines; the coupling and headroom rule | No difficulty ladder; mostly not math or code |

**The gap:** nothing combines a generated, structurally controlled ladder in both Lean and code with organisations compared against matched baselines at a stated dollar budget.

## 4. Where our earlier thinking was wrong or naive

- **We framed it as picking an existing benchmark.** The survey recommended Commit0 as primary and SWE-bench Pro as a second axis. Static sets saturate, and Commit0 alone gives no ladder: its only difficulty is library size. It is better used as a real-world anchor to check that the generated ladder predicts real work.
- **We over-read CAID.** Its +14.7 points was on Commit0-Lite and cost 1.7–4.3× the single agent's, with no cost-matched baseline. Our cards said it reported no tokens. It does report relative cost, but it isn't evidence that organisation helps at equal spend.
- **We treated "one agent" as the baseline.** With checkable tasks, best-of-k with selection is the stronger and cheaper bar.
- **We treated difficulty as hardness.** Coupling matters as much, and it flips the sign of the effect.
- **"Fixed token budget" breaks once models are mixed.** The literature points to dollars, which is a question for you below.

## 5. Questions to settle together

1. Budget unit: hard cap in list-price dollars, with tokens by type alongside and checker calls metered, rather than raw tokens?
2. Budget per rung: the same budget on every rung, or scaled to each rung's reference cost (which keeps "how far" separate from "how cheaply")?
3. Credit: do verified intermediate results count, or only the final target, including for runs stopped at the cap?
4. Ladder tracks: given versus hidden intermediate results as two separate ladders, with coupling as its own knob?
5. The bar: does an organisation "help" only if it beats both a full-budget single agent and best-of-k at the same budget?
6. Realism: a generated ladder anchored on a few real tasks; how many anchors, and do product-style tasks (a web app, later change requests) come now or later?
7. Wall-clock: what single concurrency limit is fair to all organisations, including the single agent?
8. Runs and cost: how many repeats per setting can we afford (5 as a floor), and which reference systems set the difficulty scale?

Parked for later unless you want them now: may a team keep a library between tasks; should agents have private payoffs (needed before OSO-style credit means anything); are model judges allowed anywhere; and who writes and audits the Lean statements.

## 6. Key sources

- METR, Q4 2026 capability update (time horizons, swarms): https://metr.org/blog/2026-11-20-q4-2026-capability-update/
- PACE: https://arxiv.org/abs/2611.17610
- Equal-budget ladder (He et al.): https://arxiv.org/abs/2611.32606
- Kim et al., Scaling agent systems: https://arxiv.org/abs/2512.08296
- LEVER: https://arxiv.org/abs/2610.11862
- Debate and mixture-of-agents against self-consistency (ACL SRW 2026): https://aclanthology.org/2026.acl-srw.1.pdf
- LEGO-Prover: https://arxiv.org/abs/2310.00656 ; case study: https://arxiv.org/abs/2504.03048
- CAID: https://arxiv.org/abs/2603.21489
- Anthropic C compiler: https://www.anthropic.com/engineering/building-c-compiler
- HAL: https://arxiv.org/abs/2510.11977 ; cost follow-up: https://arxiv.org/abs/2611.21515
- GSM-∞: https://arxiv.org/abs/2502.05252 ; DyVal: https://arxiv.org/abs/2309.17167 ; TaskCraft: https://arxiv.org/abs/2506.10055 ; Reasoning Gym: https://arxiv.org/abs/2505.24760
- AlphaProof: https://www.nature.com/articles/s41586-025-09833-y
- PutnamBench: https://trishullab.github.io/PutnamBench
- Commit0: https://arxiv.org/abs/2412.01769 ; NL2Repo-Bench: https://arxiv.org/abs/2512.12730 ; Vibe Code Bench: https://arxiv.org/abs/2603.04601
- CABRA: https://arxiv.org/abs/2610.10610 ; Zero2Repo: https://arxiv.org/abs/2609.38269
- Draft–Sketch–Prove: https://arxiv.org/abs/2210.12283 ; DeepSeek-Prover-V2: https://arxiv.org/abs/2504.21801 ; Hilbert: https://arxiv.org/abs/2509.22819 ; LeanMarathon: https://arxiv.org/abs/2606.05400
- FATE: https://arxiv.org/abs/2511.02872 ; AutoformBench: https://arxiv.org/abs/2611.33165
- Prompt-caching prices (secondary, conflicting): https://artificialanalysis.ai/models/caching
- Cursor reward-hacking audit: https://cursor.com/blog/reward-hacking-coding-benchmarks
- Lean benchmark faults: https://arxiv.org/abs/2606.29493 ; Comparator: https://reservoir.lean-lang.org/@leanprover/Comparator
- Multi-agent Lean formalisation (ATLAS/AutoformBot): https://arxiv.org/abs/2605.29955
- Colleague's Lean sets and results (reference only): `lean/README.md`, `docs/findings.md` at the repo root
