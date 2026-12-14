# Which existing coding benchmarks could compare ways of organising coding agents?

*Survey for the client's benchmark thread (goals-1, purpose). Problem Expert, 2026-12-14. Facts checked on the web on this date; anything not checked is marked "unverified".*

## The point

No existing benchmark compares **orchestration mechanisms** (one agent, manager and workers, a shared pool with credit flow-back like OSO, markets, debate) at **equal token budgets**. Nearly all coding benchmarks score one agent on one task at a time. But two kinds of existing benchmark fit well enough to build on, so we should **adapt, not invent**:

1. **Primary: Commit0** (build a whole Python library against its unit tests). It is the only mature benchmark whose tasks naturally split into many pieces that several agents can work on at once, it gives partial credit (share of tests passed), and a 2026 study already used it to show a manager with parallel workers beating a single agent by 14.7 points.
2. **Second axis: SWE-bench Pro** (731 public real-repo fixes, multi-file, contamination-resistant), or **SWE-rebench** if we want fresh monthly tasks with published tokens and cost per task. These test whether a mechanism helps on ordinary, mostly sequential engineering work, which is where several studies find that extra agents *hurt*.
3. **Cheap development set: Commit0's "lite" split (16 libraries)**, plus the Terminal-Bench 2.0 harness (Harbor) as the plumbing to run agents in containers and record their tokens.

What we would build on top either way: a common agent interface every mechanism plugs into, per-agent token and dollar accounting, and a hard budget per task, so mechanisms are compared at the same spend.

## What matters for our purpose

- **Can the work be split?** Orchestration only has room to matter when a task has parts several agents can do at once. Single-function puzzles leave nothing to organise.
- **Partial credit.** A score that counts tests passed (not just pass/fail per task) shows *how much* each mechanism got done for its tokens.
- **Contamination.** Old public tasks are likely in models' training data; a mechanism's score then partly measures memory.
- **Cost reporting.** Few leaderboards report tokens or dollars per task; those that do are where our "efficiency per token" can be compared with outside results.
- **Cost to run.** Containers per task, GPUs, dataset size.

## Comparison

| Benchmark | What it measures | Size | Task length | Splittable among agents? | Contamination risk | Licence | Infra cost | Tokens/cost reported? | Fit |
|---|---|---|---|---|---|---|---|---|---|
| **Commit0** | Implement a library from spec and empty skeleton; unit-test pass rate | 54 libraries (57 per PyPI page); lite 16 | Whole project | **Yes**: many functions with dependencies; manager-worker study exists | Medium (popular libraries; spec is public) | Benchmark open source; libraries keep their own licences (unverified per library) | Docker per library; moderate | No | **High (primary)** |
| **SWE-bench Pro** (public) | Resolve real issues in GPL repos; hidden tests | 731 public (1,865 total; rest held out) | Multi-file, long-horizon | Partly (one issue; agents can split search, fix, review) | Lower by design (copyleft repos); an audit found 32% of gold patches copied elsewhere online | GPL source repos; dataset on Hugging Face | Docker per task; moderate | Leaderboard mixes capped and uncapped cost runs; no clean per-task cost | **High (sequential-work axis)** |
| **SWE-rebench** | Same task type, freshly collected each month | Rolling monthly sets (21,000+ task pool) | Multi-file | Partly | **Low** (fresh tasks) | Open dataset (licence unverified) | Docker per task | **Yes**: tokens and cost per problem on leaderboard | High (efficiency comparisons) |
| **SWE-bench Verified** | Real Python issue fixes | 500 | Mostly small, under an hour for an expert | Little | **High**: one lab stopped reporting it (Feb 2026) as contaminated | MIT harness | Docker per task | Via HAL (cost-accuracy frontier) | Low; legacy anchor only |
| SWE-bench Lite / Multimodal | Easier subset / visual JavaScript issues | 300 / 517 | Small to multi-file | Little | High / medium | MIT harness | Docker | No | Low |
| **Multi-SWE-bench** | Issue fixes in 7–8 languages | 1,632–2,132 (sources differ); mini 400 | Multi-file | Partly | Medium | Open (licence unverified) | Docker, many toolchains | No | Medium (if languages matter) |
| SWE-Gym / SWE-smith | Training environments, not benchmarks | 2,438 / ~50,000 instances | Small to multi-file | Little | n/a | SWE-smith toolkit MIT; data licence unverified | Docker | No | Low (a source of extra dev tasks only) |
| **Terminal-Bench 2.0** (Harbor) | Hard terminal tasks (build, debug, sysadmin) | 89 (2.1: 26 revised) | Single long task | Little | Low–medium | Licence unverified | Container per task; light | Harbor records tokens and cost; leaderboard needs 5 runs | Medium; **harness worth reusing** |
| LiveCodeBench (Pro) | Competitive programming, refreshed | Hundreds of problems | Single function | No | Low when fresh; Pro's public refresh stopped after Q3 2025 | Open | Cheap | No | Low |
| Aider polyglot | Exercism exercises in 6 languages | 225 | Single file | No | High | Exercism MIT (unverified) | Cheap | **Yes**: dollars per full run | Low; a cheap smoke test |
| HumanEval / MBPP / BigCodeBench | Single functions | 164 / ~1,000 / 1,140 (BigCodeBench count unverified) | Single function | No | High (HumanEval, MBPP) | Open | Very cheap | No | Very low: one-shot, nothing to organise |
| SWE-Lancer Diamond | Freelance tasks priced in dollars; end-to-end tests; manager tasks | 502 public tasks worth $500,800 (1,488 total) | Multi-file, web app | Partly; includes "manager" choice tasks | Medium | Open on GitHub (licence unverified) | One large Docker image | Dollar value earned (not tokens) | Medium: dollars earned is a natural productivity unit |
| RE-Bench (METR) | ML research engineering vs human experts | 7 environments | 2–8 hours each | Some | Low | Open source | **GPUs** | Score vs time budget | Low (too few tasks, GPU cost) |
| MLE-bench | Kaggle competitions | 75 (low-complexity split 22) | Whole project, up to 24 h | Some | Medium | Open | **Very high** (GPU, 3.3 TB data; one outside estimate ~$48,000 a reading) | Tokens reported in paper | Low (cost) |
| DevBench / ProjectEval / ProjDevBench | Build a project from requirements | ProjDevBench 20 problems; ProjectEval web and console tasks | Whole project | **Yes** | Low–medium | Open (unverified) | Light | No | Medium; small, partly LLM-judged |
| **MSEval** (2026) | Multi-agent from-scratch full-stack builds; 10 coordination topologies | 10 projects | Whole project | **Yes, built for it** | Low | Paper CC BY 4.0; code licence unverified | Medium (CI/CD, deploys) | **Yes**: cached-token cost and wall-clock | High as a model to copy; too small as the main set |
| MultiAgentBench (MARBLE) | Collaboration and competition in 6 domains incl. coding | Small per domain | Varies | Yes | Low | Open | Light | Partial | Low–medium; coding part is thin |

## What the multi-agent studies say (and why a single-agent baseline is essential)

- **Organisation matters about as much as the model.** MSEval (July 2026) ran 10 coordination topologies on the same tasks and models: scores moved by over 30 points and wall-clock time doubled with topology alone. Structured pipelines did best; heavy managerial oversight did worse.
- **Splitting helps only when the work splits.** A large 2025–26 study across 180 configurations found centralised coordination improved decomposable tasks by up to 81% but every multi-agent variant *hurt* sequential tasks (by 39–70%), and gains vanished once a single agent already scored above about 45%.
- **Manager-worker on Commit0 works.** CAID (2026) has a manager plan dependency-aware subtasks and run workers in separate git worktrees, merging by tests: +14.7 points on Commit0, +25.6 on PaperBench, over single agents. It did not report tokens, so efficiency is open.
- **Multi-agent systems fail in recognisable ways.** The MAST study (NeurIPS 2025) catalogued 14 failure modes in 3 groups (specification, misalignment between agents, verification) across 7 frameworks; gains on standard benchmarks were often minimal.
- **Where tokens go.** In ChatDev runs, review and refinement took about 59% of tokens, mostly input tokens (re-reading context). Calls and re-reading, not per-token price, drive cost.
- **The harness alone can change cost fourfold.** One vendor ran the same model on the same 50 Terminal-Bench tasks under two harnesses: 4x the cost and a 13-point score gap, because one harness stops stuck trials early. Our comparisons must hold the harness fixed and vary only the mechanism.
- **Cost-aware leaderboards exist but are thin.** HAL (Princeton, ICLR 2026) plots accuracy against cost; it found most steps along its cost frontiers are not statistically distinguishable with the tasks available. SWE-Effi scores resolve rate per token or dollar budget (area under the curve up to e.g. 2 million tokens). SWE-rebench and Aider publish cost per task or run. These give us ready metrics for "efficiency per token".

## This repository's in-house coding sets (facts only)

The colleague's experiment built its own coding sets in `code/`: tiny, lang, db, and a layered SQL database in three nested sizes (sql: 20 targets, 82 functions; sql40: 40 targets; sql70: 70 targets, 200 functions), each function capped at 200 code tokens so big targets must be built from shared helpers. The sql references and hidden tests are private (git-ignored). Runs are listed in `src/lean/names.ts` and stored in `results/community/` (folders `code-*`). These sets are designed for decomposition among several labs, but they are team-written, small, and tied to that experiment's harness; per goals-1 we are not building on them.

## Recommendation

1. **Primary: Commit0** (full, 54 libraries) as the main productivity test for mechanisms that split work. Score: unit tests passed, per million tokens and per dollar, at a fixed budget per library.
2. **Second axis: SWE-bench Pro public** (or SWE-rebench's latest monthly set, which also gives published tokens and cost to compare against). Shows whether a mechanism's overhead costs it on ordinary sequential fixes.
3. **Development set: Commit0 lite** (16 libraries), run in containers through Harbor (the Terminal-Bench 2.0 harness) or our own thin runner; Aider polyglot as a minutes-long smoke test of the plumbing.

**What we have to build on top:**
- **A common agent interface:** each mechanism (single agent, manager-workers, OSO pool with flow-back, auction, debate) is a plug-in that gets the same task, tools, workspace and model.
- **Token and dollar accounting** per agent, per task and per role (input, output, cached), priced at list rates; logs replayable.
- **Budget controls:** a hard token or dollar cap per task, the same for every mechanism, and stop rules for stuck agents applied identically.
- **Merging work from parallel agents** (git worktrees and test-based merges, as in CAID).
- **Statistics:** several runs per mechanism, results with ranges, the measure fixed before runs (HAL's finding shows small task sets cannot separate close results).

## Could not verify

Licences of Terminal-Bench/Harbor, SWE-rebench data, Multi-SWE-bench, SWE-Lancer and individual Commit0 libraries; BigCodeBench's current size; Multi-SWE-bench's exact count (sources disagree); the current SWE-rebench cost figures (only third-party snapshots seen); whether CAID's +14.7 used the full or lite Commit0 split.

## Sources

- Commit0: https://arxiv.org/abs/2412.01769 ; https://pypi.org/project/commit0 ; https://github.com/commit-0/commit0
- CAID (manager with parallel workers on Commit0, PaperBench): https://arxiv.org/abs/2603.21489
- SWE-bench Pro: https://arxiv.org/abs/2509.16941 ; https://scaleapi.github.io/SWE-bench_Pro-os ; https://scale.com/leaderboard/swe_bench_pro_public ; Epoch review https://epoch.ai/benchmarks/swe-bench-pro/review ; AgentSeal audit https://discuss.huggingface.co/t/agentseal-a-corpus-availability-audit-of-swe-bench-pro/177267
- SWE-bench Verified contamination: https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/ ; https://epoch.ai/benchmarks/swe-bench-verified/review ; https://arxiv.org/abs/2506.12286
- SWE-rebench: https://arxiv.org/abs/2505.20411 ; https://nebius.com/blog/posts/introducing-swe-rebench ; https://swe-rebench.com
- SWE-bench Multimodal: https://arxiv.org/abs/2410.03859 ; https://swebench.com/multimodal
- Multi-SWE-bench: https://arxiv.org/abs/2504.02605 ; https://huggingface.co/datasets/ByteDance-Seed/Multi-SWE-bench
- SWE-smith / SWE-Gym: https://github.com/SWE-bench/SWE-smith ; https://arxiv.org/abs/2412.21139
- Terminal-Bench 2.0 and Harbor: https://arxiv.org/abs/2601.11868 ; https://tbench.ai/leaderboard ; https://github.com/harbor-framework/terminal-bench
- Harness changes cost: https://toloka.ai/blog/same-model-same-tasks-4-times-the-cost-the-harness-nobody-reports/
- LiveCodeBench / Pro: https://arxiv.org/abs/2403.07974 ; https://arxiv.org/abs/2506.11928 ; 2026 re-evaluation review https://arxiv.org/abs/2610.38977
- Aider polyglot: https://aider.chat/docs/leaderboards ; https://aider.chat/2024/12/21/polyglot.html
- SWE-Lancer: https://arxiv.org/abs/2502.12115 ; https://github.com/openai/SWELancer-Benchmark
- RE-Bench: https://arxiv.org/abs/2411.15114
- MLE-bench: https://arxiv.org/abs/2410.07095 ; https://github.com/openai/mle-bench ; cost estimate https://sallysliu.substack.com/p/deep-dive-on-openais-mle-bench-93f2aae10a8a
- ProjectEval / ProjDevBench: https://arxiv.org/abs/2503.07010 ; https://arxiv.org/abs/2602.01655
- MSEval (coordination topologies): https://arxiv.org/abs/2607.27877 ; https://github.com/robinren03/MSEval
- MultiAgentBench: https://arxiv.org/abs/2503.01935
- Scaling agent systems (single vs multi-agent): https://arxiv.org/abs/2512.08296
- MAST failure taxonomy: https://arxiv.org/abs/2503.13657
- Token use in ChatDev: https://arxiv.org/abs/2601.14470 ; ChatDev https://arxiv.org/abs/2307.07924 ; MetaGPT https://arxiv.org/abs/2308.00352
- HAL (cost-accuracy leaderboard): https://hal.cs.princeton.edu/ ; https://arxiv.org/abs/2510.11977
- SWE-Effi (effectiveness under token budget): https://arxiv.org/abs/2509.09853
