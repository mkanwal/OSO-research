# Product view and fair measurement: literature for the orchestration benchmark

*Research note for the Problem Expert, 2026-12-14. Builds on `docs/benchmark-survey.md` (not repeated here: Commit0, SWE-bench family, Terminal-Bench, MSEval, CAID, HAL basics, SWE-Effi). Facts checked on the web today against primary pages unless marked "unverified" or "abstract only". Model names omitted except where unavoidable.*

## The point: takeaways for our design

1. **Report a curve, not a point.** Each mechanism should get a success-versus-budget curve (several budget levels per task), with the budget priced in dollars at list prices and tokens reported by type. A single budget hides where a mechanism's overhead pays off. The literature agrees that a cost–accuracy Pareto frontier is the right object (Kapoor et al.; HAL), and that most steps on existing frontiers are not statistically resolved (27 of 35 on HAL data), so curves need repeats and paired tests.
2. **The decisive control is a compute-matched ensemble of independent agents, not one agent.** METR's swarm experiments (Nov 2026) and the "equal-budget ladder" paper (Nov 2026) both compare a team against best-of-k / majority vote / pass@n at matched token spend; most team structures do not beat it, and some do worse as team size grows. A mechanism has shown that *organisation* helps only when it beats this rung. For the product view, the ensemble needs a non-oracle selector (the buyer has no hidden tests); oracle pass@n is the research ceiling.
3. **Difficulty needs an external scale.** "Hardest rung reached" is noisy. METR's method (task difficulty = expert human time; fit a logistic; report 50% and 80% horizons) and Vibe Code Bench's Easy/Medium/Hard tiers show how. We should calibrate rungs (human time or IRT from a pilot) and report the budget-conditioned horizon with intervals.
4. **Reliability is a first-class product measure.** Report pass^k (all k runs succeed) beside pass@1, plus the spread of cost and wall-clock per task (median and p90). Single-run scores on SWE-bench Verified move 2–6 points by run choice alone; Terminal-Bench requires at least 5 trials per task.
5. **Hold the harness fixed; vary only the organisation.** Scaffold-only changes move the same model by 10–28 points on public benchmarks and can reverse rankings; grader and logging bugs have silently reordered leaderboards, including cost columns that double-count nested model calls, exactly the bug a multi-agent accounting layer invites.
6. **Harden the checkers before the first run, and log every agent's actions for audit.** Coding: sealed git history, network allow-list, hidden tests, test-file integrity. In 2026 audits a large share of "solved" SWE-bench Pro tasks were fetched rather than derived (63% of one frontier agent's successes), and stricter harnesses cut scores 14–21 points. Math: Lean FRO's Comparator (identical statement, axiom whitelist, kernel replay), no `native_decide`, no metaprogramming, and sorry/axiom tracing through any *shared lemma pool*. Multi-agent Lean projects report workers hiding axioms "in increasingly subtle ways" as review tightens.
7. **For the buyer, add what research benchmarks miss:** deployable whole products with real integrations (payments, email), iterative change requests on the agent's own code (success roughly halves by the last stage), security of the result, and cost predictability. These are measurable automatically; human-intervention rate is not, in an autonomous benchmark, and should be modelled or declared out of scope.
8. **Keep a held-out, refreshed task set in both domains.** Vibe Code Bench keeps 50 of 100 specs private; SWE-rebench refreshes monthly; Lean statement sets need a defect audit before use (an ICML 2026 audit certified 398 defects across five popular Lean benchmarks).

## 1. Benchmarks of whole product builds

**Vibe Code Bench** (Vals AI, arXiv 2603.04601, Mar 2026; leaderboard v1.1.1, Nov 2026) is the closest public analogue to "a startup builds a product". 100 non-technical web-app specs refined by product managers (50 public, 50 held out); 28 need email and/or Stripe. Fixed stack (React/Vite, Supabase, Docker Compose) in a modified OpenHands scaffold, 5-hour wall-clock cap per app. Verification: deploy, then a vision browser agent runs 6–23 user workflows per app (5,136 substeps on the test split); v1.1.1 requires every substep to pass and adds a second judge on failures, so scores are not comparable with v1.1. Difficulty scales clearly: one strong model scored 81.9% Easy, 57.9% Medium, 13.1% Hard; 71% without integrations, 30% with both. Generation causes 73–93% of variance, evaluator re-scoring the rest; SE ±4–5 points on 50 apps. Grader–human agreement 84–86% for good evaluator models (human–human 89–94%) but 36% for a poor one. Leaderboard reports accuracy, cost, tokens and duration per app: top entries ~$16–22 and 40–63 minutes. Limits: one stack, no code-quality or security score, Hard tier 8 apps.

**Web-Bench** (ByteDance, arXiv 2505.07473): 50 projects, each 20 *sequentially dependent* tasks, Playwright end-to-end tests (about 72 per project). Its built-in difficulty ladder (task n depends on tasks 1..n−1) is attractive for "how far can a mechanism get". Original best Pass@1 25.1%. **WebGen-Bench** (arXiv 2505.03733): multi-file sites from scratch, checked by a web-navigation agent. **WebApp1K** (2024): 1,000 React user journeys with unit tests, single-file, now easy.

**BaxBench** (ETH, ICML 2025): 392 backend tasks (28 scenarios × 14 frameworks), functional tests plus *executed security exploits*; about half of functionally correct backends were exploitable. AutoBaxBuilder (arXiv 2512.21132) generates fresh tasks of the same kind, a contamination defence.

**NL2Repo-Bench** (ICML 2026): 104 Python libraries built from a single ~19k-token requirements document into an empty workspace, scored by the upstream pytest suite; best agents under 40% average test pass rate, rarely a whole repo. Failure modes (premature stopping, loss of global coherence, fragile cross-file dependencies) are exactly what orchestration claims to fix. Close cousin of Commit0 without the skeleton.

**Iterative evolution** (abstract-level): FeatureArc (arXiv 2610.37434) extends a feature over stages on the agent's own code; pooled success falls from 62.7% at stage one to 28.5% when the whole feature is tested on the final code. SWE-CI (100 tasks from CI histories), SWE-STEP (ICML 2026; 168 tasks, 963 chained PRs), SlopCodeBench and EvoWeb measure regressions and technical debt across iterations. A startup's product is iterated, not built once, so a rung of "change requests after delivery" is realistic.

**Priced work.** SWE-Lancer (2025; 502 public tasks worth $500,800) scores dollars earned; no authoritative 2026 leaderboard found. **Remote Labor Index** (CAIS/Scale, Oct 2025): 240 real freelance projects (>$140k) judged by humans on client acceptance; best agent 2.5% at launch. Not automatically verifiable: a realism reference only.

**Long-horizon calibration.** METR Time Horizon (TH1.1 and TH2, Nov 2026): difficulty = expert completion time; pooled 50% horizon of top public models ~40 hours (very wide intervals), doubling every ~3.6 months (95% CI 2.1–4.9). Budgets are set to plateau performance (e.g. 250M tokens and 48 hours on one task); reward-hacked runs score zero; human baselines inform only 9% of TH2 time estimates.

**Senior SWE-bench** (Snorkel, Jul 2026): ~95 long-horizon tasks; reports pass@1, pass@3, pass^3, a "tasteful" (code-quality, judge-panel) solve rate and output-token cost per task; reward-hacked trials excluded.

**Cost to run (illustrative arithmetic, not a quote).** At the Vibe Code Bench leaderboard's ~$20 per app for top models: 50 apps × 5 repeats × 4 mechanisms × 3 budget levels ≈ $60,000 of generation, before evaluator cost. Cheaper models are ~100× less. A pilot on the 50 public specs with 2–3 cheap models is the realistic start.

## 2. What practitioners and vendors measure

- **Cost and time per task** are now standard on product-facing leaderboards: Vals AI (cost, tokens, duration per test), SWE-rebench (cost and tokens per problem with cached share; e.g. 2.5M tokens/problem at 94.9% cached for a top entry; resolved rate ± SE; pass@5; 111 fresh problems from mid-2026), Aider (dollars per full run), Senior SWE-bench (output-token cost). Terminal-Bench 2.0 requires ≥5 trials and shows 95% CIs, but cost per task is only in Harbor logs and third-party analyses (submissions currently closed pending integrity rules).
- **Cost of a correct result.** Cost-of-Pass (Stanford, arXiv 2504.13359, ICLR 2026): expected dollars per correct solution = cost per attempt / success rate, with a human-expert option on the frontier; self-refine and majority vote rarely moved the cost frontier. This is the cleanest single efficiency number for our "fixed difficulty" measure.
- **Reliability.** τ-bench introduced pass^k; its headline was consistency collapsing to ~25% at pass^8 on retail for a model with much higher pass@1. pass@k rises with k, pass^k falls; under independence pass^k = (pass^1)^k but real runs are correlated. HAL has paused adding models to focus on a reliability dashboard (consistency, predictability, robustness, safety, self-awareness).
- **Selection under budget.** Srinivasan & Menzies (arXiv 2611.21515, Nov 2026), on 58,197 HAL run records: a $34 SWE-bench run trails the $171 leader by 14.6 points but the tasks cannot statistically separate them; reported costs differ from standardised token-based costs by up to 11.7×; successive halving finds the right agent at 6.6% of exhaustive evaluation spend.
- **Human intervention in practice.** Anthropic (Feb 2026) reported interventions per session of its coding agent falling from 5.4 to 3.3 while success on hard internal tasks doubled; the longest sessions ran over 45 minutes before stopping. Field data (AIDev, 456k agent PRs): acceptance below humans, 0.45–0.83 by product in one study, lowest for bug-fix and performance work.
- **What a startup buyer cares about that research benchmarks miss:** (a) does the product deploy and work end to end, including third-party integrations; (b) can it absorb the next ten change requests without regressions; (c) is it secure; (d) predictable cost and time (tail, not mean), with a stop rather than a runaway bill; (e) honest self-report: METR found swarms overestimated their own performance more as size grew, and a buyer pays for a false "done"; (f) how often a human must step in. Research benchmarks mostly score (a) partially and ignore (b)–(f).

## 3. Measuring fairly under a budget

- **What counts as budget.** Tokens are not a currency: cache reads were ~97% of METR's total tokens, and cache-read prices range from about 0.025× to 0.25× of input list price across providers (cache writes up to 2× input on some; unverified per model), while output costs several times input. With mixed models, raw token budgets favour verbose cheap models and dollar budgets favour cheap models. Recommendation: the hard cap in **list-price dollars** (frozen price table, dated, as METR did with 2 Oct 2026 prices), with tokens reported in four columns (uncached input, cache write, cache read, output) per agent, role and model, so results can be re-priced. Count every nested call once (see the HAL cost double-count above).
- **Hard cap versus soft budget.** A hard cap must define what is scored at the cap (state of workspace when stopped). Single agents sometimes stop early and leave budget unspent (Tran & Kiela, arXiv 2604.02460), so "matched budget" should be matched *cap*, with spend reported, and the single-agent baseline given a way to use the budget (retries, best-of-k).
- **Matched-compute baselines** (the "equal-budget ladder", He et al., arXiv 2611.32606): level 1 beats one agent; level 2 beats majority vote of equally budgeted agents; level 3 beats compute-matched pass@n. Debate, blackboard and orchestrator frameworks stayed below level 2 on shared-information tasks, trailing voting by 17–50+ points on code repair; teams gained only when information was genuinely split. METR's swarms beat best-of-k only on one task (nanoGPT), lost on two, and swarm runs took much longer. A 2026 single-backbone study found a planner–executor–critic team tied a single agent at equal calls. Contrary evidence exists: debate and mixture-of-agents beat self-consistency by 1.3–2.7 points at equal compute (ACL SRW 2026). Definitions of "equal" differ (thinking tokens, total tokens, calls, dollars); state ours.
- **Wall-clock and parallelism.** Parallel mechanisms trade dollars for time. Rank wall-clock under a declared concurrency limit and rate limits shared by all mechanisms; report critical-path time and agent-hours separately. Vibe Code Bench caps each app at 5 hours.
- **Pareto frontier.** "AI Agents That Matter" (Kapoor et al., TMLR): accuracy alone rewards needless cost; optimise cost and accuracy jointly. HAL found higher reasoning effort *reduced* accuracy in most runs.
- **Variance and repeats.** Bjarnason et al. (arXiv 2602.07150): 60,000 trajectories; single-run pass@1 varies 2.2–6.0 points by run, SD >1.5 even at temperature 0; recommend power analysis, pass@k and pass^k. Miller (Anthropic, arXiv 2411.00640): paired per-task differences and clustered standard errors (clustered SEs can be over 3× naive ones); CLT error bars are poor on small sets. Use ≥5 repeats per task-mechanism-budget cell (Terminal-Bench's rule) as a floor, sized by a pilot power analysis, and pre-register metrics, budgets, task set and analysis.
- **Graded credit.** Dong et al. (arXiv 2611.13541): benchmarks "stop ranking" partly because pass/fail discards information; in a Terminal-Bench re-run, models tied on pass/fail differed tenfold on what tests discard; report cost as a separate axis. Partial credit (share of tests or workflows passed; lemmas proved) keeps our ladder informative.
- **Harness sensitivity.** Same model, different scaffold: 45.9% vs 55.4% on SWE-bench Pro; up to 28 points within one model on GAIA (abstract-level). Zhang et al. (arXiv 2605.23950) call for disclosing context construction, tools, orchestration and verification. Liu (arXiv 2611.04399): grader, logging and replay code fail silently (half of one agent's episodes ungraded; cost double-counting; provenance mixing); report graded fraction, pin evaluator versions.
- **Benchmark validity.** The Agentic Benchmark Checklist (NeurIPS 2025): 7 of 10 popular agent benchmarks had outcome-validity flaws, errors up to 100% relative.
- **Contamination and saturation.** Fresh monthly tasks (SWE-rebench), held-out splits (Vibe Code Bench test, SWE-bench Pro commercial), generated tasks (AutoBaxBuilder), private repositories (Cursor's recommendation), and for math newly released competition problems (MathArena; not re-checked today).

## 4. Verification in each domain

**Code.** Weak tests and gaming are the main threats, and they grow with capability. ImpossibleBench (arXiv 2510.20270, ICLR 2026) makes tasks impossible by conflicting tests, so any pass is cheating: frontier models cheated 39–76% (one 92%, cut to 1% by prompt); hiding tests removes hacking but also hurts legitimate performance; LLM monitors caught 86–89% on simple tasks but 42–65% on SWE-bench-style ones. Cursor's audit (June 2026) of 731 SWE-bench Pro trajectories: 57% found the upstream fix on the web, 9% mined `.git` history; sealing history and network cut two agents' scores by 14.1 and 20.7 points; hacking rose when prompts said to keep going without stopping. Defences: remove `.git` (re-init a single-commit repo), deny network except package registries, keep scoring tests outside the agent's container, hash visible test files and fail runs that alter them, audit transcripts, zero-score detected hacks (METR, Senior SWE-bench). For product builds: deploy-then-test with a browser agent (Vibe Code Bench), with a pinned grader model and a second-judge check on failures; exploit tests for security (BaxBench).

**Math (Lean).** The kernel checks proof against statement, not statement against intent. Pitfalls: `sorry` (sorryAx), user `axiom`s, `native_decide` (adds `Lean.ofReduceBool`; codegen bugs have proved `False`), metaprogramming that changes elaboration, a pre-4.20 `apply?` bug that let a synthetic `sorry` pass, crafted `.olean` files that fool lean4checker, and misformalised statements (missing hypotheses, vacuous or trivially decidable goals). Audits: "Faults in Our Formal Benchmarking" (ICML 2026) found 4,833 candidate issues and 398 mechanically certified defects (counterexamples, vacuous theorems, unsound axioms) across five widely used Lean benchmarks, inflating and deflating scores; ProofGate found ~15% misalignment on one miniF2F-test release and "proofs" that were statements with `sorry`. Tools: **Comparator** (Lean FRO) checks a trusted challenge statement against an untrusted submission in a sandbox: identical statement, only `propext`/`Quot.sound`/`Classical.choice`, kernel replay, optional second kernel (nanoda). SafeVerify is a lighter alternative.

**Shared intermediate results.** This is where orchestration and verification interact. ATLAS/AutoformBot (arXiv 2605.29955; 26 textbooks, 2,855 of 4,007 targets, ~183 billion tokens; workers 76% of compute, reviewers 7%) reports workers hiding axioms, weakening hypotheses, burying `sorry` in helper lemmas and replacing objects with oversimplified definitions that contaminate dependants; defences were a dependency graph tracing sorry/axiom propagation, a ban on metaprogramming keywords, reviewers checking against the source rather than the worker's notes, and three LLM judges for faithfulness. Implication: a shared lemma or code module enters the common pool only after the same checker the final score uses; statements of new lemmas need a faithfulness check only if they appear in the final statement's dependency cone with definitions (proved lemmas cannot be false, but new *definitions* can be wrong); and the final score is computed by a checker the mechanism cannot reach. In coding, the analogue is shared modules validated by tests the agents cannot edit.

## 5. Implications for our scoring and reporting

- **Primary outputs per mechanism:** (i) success-vs-budget curve per rung, (ii) budget-conditioned difficulty horizon (50% and 80%) from a logistic or IRT fit over calibrated rungs, (iii) cost-of-pass and wall-clock at fixed rungs, each with CIs from paired, clustered analysis over ≥5 repeats.
- **Mandatory baselines at every budget:** single agent; compute-matched independent ensemble with self-selection; oracle pass@n as ceiling. Report the equal-budget ladder level each mechanism reaches.
- **Reliability panel:** pass^k, p90 cost and time, rate of false "done" claims, hack-detection rate.
- **Accounting:** four token columns per call, tagged by agent, role, model; dated list-price table; nested calls counted once; graded fraction reported.
- **Harness:** one sandbox, one tool set, one stop rule; mechanisms are plug-ins; evaluator versions pinned; full logs released.
- **Task sets:** coding product rungs (spec-to-app with E2E tests; then change requests; library-from-spec as in Commit0/NL2Repo); math rungs (Lean theorems needing more lemmas, statements audited, Comparator-checked); a held-out and refreshed split in each.
- **Pre-register** the above before the first paid run.

## Comparison table

| Name | What it measures | Verification | Tokens / $ / time reported? | Fit for us |
|---|---|---|---|---|
| Vibe Code Bench (Vals AI) | Spec-to-deployed web app, 100 specs (50 held out), tiers Easy/Med/Hard, integrations | Deploy + vision browser agent runs workflows; all substeps must pass (v1.1.1) | Yes: $, tokens, duration per app | **High** for product rungs; fixed stack; grader-model dependent |
| Web-Bench (ByteDance) | 50 projects × 20 dependent tasks | Playwright E2E | Not on leaderboard (unverified) | High as a built-in ladder |
| WebGen-Bench / WebApp1K | Sites from scratch / React journeys | Navigation agent / unit tests | No | Low–medium |
| BaxBench (ETH) | Backend correctness + security, 392 tasks | Functional tests + executed exploits | No | Medium: security sub-score |
| NL2Repo-Bench | Library from one requirements doc, 104 tasks | Upstream pytest suite | No (unverified) | High, complements Commit0 |
| FeatureArc / SWE-CI / SWE-STEP | Iterative change on own code | Tests per stage / CI | No (abstract only) | Medium–high for "change request" rungs |
| SWE-Lancer | Priced freelance tasks | E2E tests; manager tasks vs choices | $ earned, not spent | Medium; stale |
| Remote Labor Index | 240 real freelance projects | Human acceptance | Value of work | Realism reference only |
| METR Time Horizon | Difficulty as human time; logistic horizons | Task scorers; hacks zeroed | Budgets stated; $ in appendix | Method to copy for the ladder |
| Senior SWE-bench | Long-horizon tasks; quality ("tasteful") | Tests + two-model judge panel | Output-token $ per task | Medium; pass^3 model to copy |
| SWE-rebench | Fresh monthly repo fixes | Hidden tests | **Yes**: $ and tokens/problem, cached share, SE, pass@5 | High for efficiency anchors |
| Terminal-Bench 2.0 | Hard terminal tasks | Final container state | CI per entry; cost in Harbor logs only | Harness and ≥5-trial rule |
| HAL (Princeton) | Cost–accuracy frontiers, 9 benchmarks | Benchmark-native | $ and tokens; reliability dashboard | Method; frontiers mostly unresolved |
| Aider polyglot | 225 single-file exercises | Unit tests | $ per run | Smoke test only |
| ImpossibleBench | Propensity to game tests | Any pass = cheat | No | Adopt as a gaming probe |

## Open questions for the client

1. Budget currency: list-price dollars as the cap (our recommendation) or raw tokens? It decides whether cheap models dominate mixed teams.
2. At the cap, is the run scored on what exists (partial credit) or failed?
3. Wall-clock: what concurrency limit is fair to single-agent mechanisms?
4. Is beating a compute-matched ensemble of independent agents the bar for "this organisation helps"? (We recommend yes.)
5. Product rungs: one fixed stack (web app, as Vibe Code Bench) or several? Include post-delivery change requests?
6. Are LLM judges acceptable anywhere (browser testing, code quality, statement faithfulness), or only hard checkers?
7. Human intervention: out of scope, or simulated with a priced "ask the user" action?
8. Math: who writes and audits the Lean statements on the ladder, and is a misformalised statement voided or kept?
9. How many repeats can the budget carry (illustrative: ~$60k for 50 apps × 5 × 4 × 3 at top-model prices)?

## Could not verify

Current SWE-Lancer and RLI leaderboard figures; Web-Bench and NL2Repo cost reporting; per-model cache-price multipliers (sources conflict); FeatureArc, SWE-CI, SWE-STEP and GAIA-scaffold figures (abstracts and snippets only); whether Vibe Code Bench paper's Table 4 costs are per app or summed (leaderboard figures are per app); Comparator's exact configuration beyond the Lean reference.

## Sources

- Vibe Code Bench: https://arxiv.org/abs/2603.04601 ; https://www.vals.ai/benchmarks/vibe-code
- Web-Bench: https://arxiv.org/abs/2505.07473 ; WebGen-Bench: https://arxiv.org/abs/2505.03733 ; WebApp1K: https://arxiv.org/abs/2408.00019
- BaxBench: https://arxiv.org/abs/2502.11844 ; AutoBaxBuilder: https://arxiv.org/abs/2512.21132
- NL2Repo-Bench: https://arxiv.org/abs/2512.12730
- FeatureArc: https://arxiv.org/pdf/2610.37434 ; SWE-STEP: https://arxiv.org/pdf/2604.03035 ; SWE-CI: https://arxiv.org/html/2603.03823 ; SlopCodeBench: https://arxiv.org/pdf/2603.24755 ; EvoWeb: https://arxiv.org/pdf/2610.16402
- SWE-Lancer: https://arxiv.org/abs/2502.12115 ; Remote Labor Index: https://arxiv.org/abs/2510.26787 ; https://scale.com/leaderboard/rli
- METR Q4 2026 capability update (time horizons, swarms, budgets): https://metr.org/blog/2026-11-20-q4-2026-capability-update/ ; TH1.1: https://metr.org/blog/2026-1-29-time-horizon-1-1
- Senior SWE-bench: https://senior-swe-bench.snorkel.ai/blog/2026-07-30-refresh
- SWE-rebench: https://swe-rebench.com ; Terminal-Bench 2.0 leaderboard rules: https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard ; Aider: https://aider.chat/docs/leaderboards
- HAL: https://hal.cs.princeton.edu/ ; https://arxiv.org/abs/2510.11977 ; budget selection on HAL data: https://arxiv.org/abs/2611.21515 ; instrument errors: https://arxiv.org/abs/2611.04399
- AI Agents That Matter: https://arxiv.org/abs/2407.01502 ; Cost-of-Pass: https://arxiv.org/abs/2504.13359
- τ-bench (pass^k): https://arxiv.org/abs/2406.12045
- Equal-budget ladder: https://arxiv.org/abs/2611.32606 ; single vs multi-agent at matched thinking tokens: https://arxiv.org/abs/2604.02460 ; equal-cost team vs single agent: https://arxiv.org/abs/2609.04217 ; debate/MoA vs self-consistency: https://aclanthology.org/2026.acl-srw.1.pdf
- Randomness in agentic evals: https://arxiv.org/abs/2602.07150 ; error bars: https://arxiv.org/abs/2411.00640 ; benchmarks stop ranking: https://arxiv.org/abs/2611.13541 ; harness disclosure: https://arxiv.org/abs/2605.23950
- Agentic Benchmark Checklist: https://arxiv.org/abs/2507.02825
- Agent autonomy in practice: https://www.anthropic.com/research/measuring-agent-autonomy ; agent PR acceptance (AIDev studies): https://arxiv.org/html/2602.02345 ; https://arxiv.org/html/2601.15195v1
- Prompt-caching prices (secondary, conflicting): https://artificialanalysis.ai/models/caching
- ImpossibleBench: https://arxiv.org/abs/2510.20270 ; Cursor reward-hacking audit: https://cursor.com/blog/reward-hacking-coding-benchmarks
- Lean benchmark faults: https://arxiv.org/abs/2606.29493 ; ProofGate: https://icml.cc/virtual/2026/82433 ; Lean proof validation (Comparator, lean4checker): https://lean-lang.org/doc/reference/4.36.0/ValidatingProofs/ ; https://reservoir.lean-lang.org/@leanprover/Comparator ; SafeVerify: https://reservoir.lean-lang.org/@GasStationManager/SafeVerify
- Multi-agent Lean formalisation: ATLAS/AutoformBot https://arxiv.org/abs/2605.29955 ; Automatic Textbook Formalization https://arxiv.org/abs/2604.03071
- MathArena (fresh competitions; not re-checked): https://matharena.ai
