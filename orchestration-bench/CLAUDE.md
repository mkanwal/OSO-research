# OSO experiment: project guide

@.claude/firm/FIRM.md

This project runs on the engineering firm. The firm's rules above apply in full. This file adds only what is specific to OSO experiment:
- Where this file is stricter, it wins.
- A firm rule is loosened only where section 3 records the client's OK.
- Never edit `.claude/firm/`. To change the firm, follow `FIRM.md` §6.

## 1. The project

- **What it is:** Tests whether OSO's rules (share ideas at once, credit flows back) get research further for the same money than traditional rules, by simulation and with AI models proving Lean theorems.
- **Started:** 2026-12-14
- **Task IDs:** `EXP-###`

## 2. Team

The PM keeps this table current (rule 5). Full role descriptions: `.claude/firm/roles.md`.

| Role | Status | Since |
|---|---|---|
| PM | Active | 2026-12-14 |
| Problem Expert | Active | 2026-12-14 |
| Implementation Lead | Active | 2026-12-14 |
| Auditor | Active | 2026-12-14 |
| Documentation Steward | Active | 2026-12-14 |
| UI/UX Engineer | Active, reports to the Lead | 2026-12-14 |
| Storyteller | Active | 2026-12-14 |
| Simplifier | Active | 2026-12-14 |
| Designer | Active | 2026-12-14 |
| Process Engineer | Active | 2026-12-14 |

## 3. Project rules

Additions and tightenings of firm rules for this project. A loosening is listed only with the date the client approved it.

- **Everything of ours lives in `orchestration-bench/`** (client's OK in chat, 2026-12-14). The repo root and every other folder are the colleague's experiment work: read them, cite them from the repo root (for example `docs/findings.md`), never change them. Paths in this file and in our records are relative to this folder. Start sessions in this folder so this file and the firm's skills load.
- **Work in the client's fork, merge by pull request** (client's OK in chat, 2026-12-14). The working repo is the fork `mkanwal/oso-research`; anything worth merging goes to `open-science-org/experiment` as a pull request from the fork, holding only `orchestration-bench/` changes. Keep the fork in sync with upstream `master`.
- **Push only to the fork.** Pushes to `open-science-org` are refused from cloud sessions; push the working branch and backups to `mkanwal/oso-research` as FIRM "Keeping work safe" says. (The no-push loosening of 2026-12-14 ended the same day, once the fork was attached.)

## 4. Where things live

| What | Where |
|---|---|
| Code and records (master) | GitHub fork `mkanwal/oso-research`, folder `orchestration-bench/`; upstream `open-science-org/experiment` takes pull requests. The working branch is set per session |
| Goals and priorities | `specs/goals.md` |
| Decision log and card index | `specs/decision-log.md` |
| Tech plan | `specs/tech-plan.md` |
| Design record | `specs/design.md` |
| The project's look (style kit) | `specs/style.md` |
| Simplifier's record | `specs/simplicity.md` |
| Process record / usage log | `specs/process.md` / `boards/usage-log.md` |
| Task board / board log | `boards/board.md` / `boards/board-log.md` |
| Decision card pages | `docs/cards/` (answers in each page's store, collection `responses`) |
| People's docs | `docs/index.md` (OSO overview `docs/oso-overview.md`, benchmark survey `docs/benchmark-survey.md`) |

## 5. Commands and checks

- **Back up after each commit:** `bash scripts/backup-branch.sh <task-slug>`. The "Tidy backup branches" workflow is parked in `.github/workflows/` inside this folder, so it does not run (GitHub only runs workflows from the repo root): merged backups stay until deleted by hand on GitHub.
- **Restore services after a restart:** (none yet)
- **Run folders are not in git** (`runs/`, `build/`). If they are gone, make them again; all are deterministic:
  - the practice run: `python3 -m orchbench practice` writes `runs/practice-toy` among others (see `specs/tech-plan.md`; the whole command took 2 h 57 min);
  - the runs on coding tasks and Lean proofs alone (`runs/practice-code`, `-code-given`, `-lean`, `-lean-given`; about 16 minutes on 4 processes, needs Lean at `/home/user/tools/lean` or `LEAN_HOME`): `python3 -c "from dataclasses import replace; from orchbench.practice import FULL, study_a; study_a(replace(FULL, real=FULL.real[1:]))"`
  - the six practice worlds: `python3 -m orchbench worlds --jobs 4` (about 35 seconds) writes `runs/world-<name>/`.
- **Build the race page** (eleven sets: the practice run, the four sets on coding tasks and Lean proofs, the six worlds): `python3 -m orchbench viewer runs/practice-toy runs/practice-code runs/practice-code-given runs/practice-lean runs/practice-lean-given runs/world-plain runs/world-long-conversations-tire runs/world-agents-get-stuck runs/world-shared-blind-spots runs/world-hard-to-choose runs/world-slips-add-up --out build/viewer`
- **Checks before handing back code** (run from this folder; all must pass):
  - The exporter's and the worlds' tests: `python3 -m pytest -q -m "not slow" tests/test_viewer.py tests/test_worlds.py -p no:cacheprovider`
  - The race page's unit tests: `node --test viewer/test/*.test.js`
  - The race page in a browser, on a phone and a big screen, in every set: build the page (above), then `node viewer/test/browser.js build/viewer` (about 17 minutes, so run it in the background; a part can be run by name, for example `node viewer/test/browser.js build/viewer rests`). It needs all eleven sets in the build.
  - After a change to what the race page shows, or to its data, its numbers and its texts against the run folders and settings, at the end of a race, during it, and in the panel `What it wrote` (1 to 3 minutes each, so run them in the background). Never pass `runs/practice-*`: it also matches `runs/practice-quick`, which is not on the page.
    - `node viewer/test/numbers.js build/viewer runs/practice-toy`
    - `node viewer/test/numbers.js build/viewer runs/world-*`
    - `node viewer/test/numbers.js build/viewer runs/practice-code runs/practice-code-given runs/practice-lean runs/practice-lean-given`
    - `node viewer/test/mid.js build/viewer runs/practice-toy runs/world-*`
    - `node viewer/test/mid.js build/viewer runs/practice-code runs/practice-code-given runs/practice-lean runs/practice-lean-given`
    - `node viewer/test/texts.js build/viewer runs/practice-code runs/practice-code-given`
    - `node viewer/test/texts.js build/viewer runs/practice-lean runs/practice-lean-given`
  - After a change to `orchbench/report.py`: `python3 -m pytest -q tests/test_together.py -m "not slow" -p no:cacheprovider`

## 6. Decisions in force

One line each. The source and full wording are in `specs/decision-log.md`.

- Aim: a benchmark for orchestrating coding agents (productivity, efficiency per token); OSO is one mechanism of several (goals-1).
- Mechanisms: simple structures first (single agent, manager with parallel workers); build a flexible coordination layer for OSO-type designs later (goals-2).
- Budget unit: list-price dollars from a dated price sheet, tokens logged alongside (chat 2026-12-24).
- Same budget on every rung, run at two or three levels; amounts not set (chat 2026-12-24).
- Ranking counts finished tasks only; checked partial progress is logged beside it, never ranked (chat 2026-12-24).
- Main ladder hides the intermediate steps and alone ranks; a smaller steps-given set is diagnosis only (chat 2026-12-24).
- Two kinds of task, loose and tight, each with its own ladder and reported separately (chat 2026-12-24).
- The bar: a team must beat both a full-budget single agent and best of several separate tries, at the same budget, clear of random variation; the tries' own pick is the bar, the checker's pick is shown as a ceiling (chat 2026-12-24).
- Generated tasks first; a small real set before any claim about real work; product builds later (chat 2026-12-24).
- Every setup may run at most four agents at once, to start; a setting (chat 2026-12-24).
- At least five repeats per reported result; the practice run sets the real number; no model spending until the client approves a priced plan (chat 2026-12-24).
- Difficulty is the number of steps in our reference solution; the single agent checks that more steps really is harder (chat 2026-12-24).
- Measures, under a fixed budget: hardest task achieved on a difficulty ladder, and efficiency at fixed difficulty; tokens, dollars and wall-clock all ranked; judged from a startup customer's view and for research truth (goals-2).
- Domains: coding and math (proofs that need intermediate lemmas); both verifiable (chat 2026-12-14).
- Overnight build approved 2026-12-24 (five parts, no real models, no model money, no pull request); scope and limits in the decision log (chat).
- Mechanisms may mix models (goals-2). First milestone: the harness alone, on a smoke test (goals-2).
- The colleague's work may be read for reference, but our design is rethought from first principles (chat 2026-12-14).
- The client's thread is separate from the colleague's experiment work in this repo; we don't build on it directly (goals-1).

## 7. Open with the client

- After the practice run: a priced plan for the first real-model comparison, with a model key and a spending limit from the client.
- Budget, bar for a result, stop rule: deferred (goals-1).
