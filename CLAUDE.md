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

- **No pushes or backup branches for now** (loosens FIRM "Keeping work safe" items 2 and 6; client's OK in chat, 2026-12-14). Pushes to `open-science-org` are refused, and the client asked not to worry about GitHub: work stays committed on the local working branch, and anything worth merging goes in later as a pull request. Risk accepted: work not on GitHub is lost if the cloud session ends.

## 4. Where things live

| What | Where |
|---|---|
| Code and records (master) | GitHub `open-science-org/experiment`; the working branch is set per session |
| Goals and priorities | `specs/goals.md` |
| Decision log and card index | `specs/decision-log.md` |
| Tech plan | `specs/tech-plan.md` |
| Design record | `specs/design.md` |
| The project's look (style kit) | `specs/style.md` |
| Simplifier's record | `specs/simplicity.md` |
| Process record / usage log | `specs/process.md` / `boards/usage-log.md` |
| Task board / board log | `boards/board.md` / `boards/board-log.md` |
| Decision card pages | `docs/cards/` (answers in each page's store, collection `responses`) |
| People's docs | `docs/index.md` |

## 5. Commands and checks

- **Back up after each commit:** `bash scripts/backup-branch.sh <task-slug>`. Merged backups are deleted by the "Tidy backup branches" workflow.
- **Restore services after a restart:** (none yet)
- **Checks before handing back code:** (the Lead fills this in once there is code)

## 6. Decisions in force

One line each. The source and full wording are in `specs/decision-log.md`.

- Aim: a benchmark for orchestrating coding agents (productivity, efficiency per token); OSO is one mechanism of several (goals-1).
- The client's thread is separate from the colleague's experiment work in this repo; we don't build on it directly (goals-1).

## 7. Open with the client

- Budget, bar for a result, stop rule: deferred (goals-1).
