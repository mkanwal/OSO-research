# OSO and the experiment so far: a short overview

*As of 14 December 2026. About a five-minute read.*

**The point in one sentence:** the tests so far show that teams of agents get further for the same money when every piece of work is shared the moment it is done; they have not shown that OSO's own addition, credit flowing back to the work a result built on, adds anything on top; and in the one clean AI test where money followed earnings, the sharing teams, OSO included, did worse than teams that worked alone.

## 1. What OSO is, and the one bet it makes

OSO (Open Science Organization) is a design for running the whole research cycle (fund, do, review, publish) on one open platform. It began in 2017, went quiet in 2020 and restarted in October 2026.

Its bet: **if every idea is published at once, and part of the value any idea earns flows back to the earlier ideas it built on, people will share sooner and build on each other more, so research gets further for the same money.** Today, work stays private until a big result is ready, the author keeps the credit, and others repeat work that already exists.

## 2. How the design works

- **An idea graph.** Every contribution (a paper, a dataset, code, a review) is an *idea*, linked to the earlier ideas it built on. Each link has a weight: how much the new idea owes that parent.
- **Sharing at once.** Ideas enter the graph as soon as they are made. In the experiment, **β** is the share of ideas published at once.
- **Credit flowing back (α).** When value reaches an idea (a bounty, funding, use), the idea keeps a share **α** for its owners and passes the rest to its parents by link weight. Each parent does the same in turn. α = 1 means nothing flows back. α = 0.2 means 80% flows back. The community sets α, not the author.
- **Money follows earnings.** Funding can be steered toward those whose work has earned value. In the experiment, **f** is the share of each round's money handed out that way, not equally.
- **Validation and review.** New ideas pass an admission check (spam, plagiarism, fit) by randomly drawn validators, then a configurable review process whose ratings keep updating over time.

**Traditional research is one setting of the same rules:** α = 1 (no flow-back) and β = 0 (nothing published until a big result).

## 3. How the experiment tests it

Every test has a tree of ideas to find, a team of agents, a budget and the rules. Most compare three setups.

| Setup | Shares at once? | Credit flows back? |
| --- | --- | --- |
| Traditional | No: private until a target is reached | No |
| Shared library | Yes | No |
| OSO | Yes | Yes (usually α = 0.2) |

Traditional against the shared library measures sharing; the shared library against OSO measures OSO's own addition.

- **Simulation.** Made-up idea graphs and formula agents; thousands of runs in minutes. Its settings are guesses: it shows how the rules play out, not that they work in real research.
- **AI-model labs.** Teams of AI agents ("labs") do real, machine-checked work: Lean proofs, which a proof checker accepts or rejects, and small coding projects, which hidden tests check. The checker stands in for validation. Peer review itself is not tested.

A result is a **finding** only when its measure was fixed before the run (usually 5 or more runs per setup, with a 95% range). Anything else is a **lead**.

## 4. Where results stand

### Findings for sharing at once

- **Simulation:** traditional research needs 3.5 to 5.7 times the money to solve half the targets, mostly because work is repeated.
- **AI labs, proofs, fixed budgets (5 runs per setup):** on the measure fixed in advance, the shared library reached the 12th target for $1.48 of work against $3.35 for traditional (−$1.86, range −$3.05 to −$0.68; only 2 of 5 traditional runs got there). The shared library also proved 13.0 of 14 targets, traditional 11.4 (+1.6, range +0.9 to +2.3), near a ceiling. An earlier set of runs, with targets as the fixed measure, gave a similar gap (+1.4). The clearest AI result for sharing so far.

### Findings for flow-back: mostly nulls

- **Simulation:** when agents choose whether to publish, flow-back makes them share more (24% of ideas at α = 1, 66% at α = 0.2). This is OSO's central claim; so far it holds only in simulation.
- **AI labs share almost everything anyway.** When labs could choose, with publishing rewarded, they published 99 to 100% of their results at every α. With the reward for publishing removed, the split was 58% at α = 1 against 93% at α = 0.2. The predicted direction, but the range (−18 to +87 points) includes no effect. Flow-back has little behaviour left to change.
- **Targets proved, OSO against the shared library:** no clear gain in any AI test. Examples: +0.4 over 20 runs per setup (range −0.1 to +0.9), +0.0 when labs could stop early, and −0.4 on the quadratic reciprocity set.
- **In recent runs labs ignored the rule.** Earlier labs (a different model) restated it in their reasoning; in one recent series (about 2,500 turns per setup) none mentioned bounties, earnings or flow-back, so OSO ran as the shared library (open issue #43).

### A finding against OSO as tested

- **When money followed earnings** (half of each round's money, same proof set, 5 runs per setup), working alone did best: traditional 10.2 of 14 targets, shared library 6.4, OSO 3.8. OSO was below the shared library by 2.6 targets (range −5.1 to −0.1); that range only just excludes zero, and the gap goes with one milestone (proved in 4 of 5 shared runs, 1 of 5 OSO runs). With fixed budgets the order reverses: the harm comes from this funding rule combined with sharing.

### Leads (worth testing, not established)

- **Flow-back goes with more groundwork.** About twice as many helper results in several tests, but no more targets.
- **Coding (one run per setup):** on the small SQL set, the shared library and OSO both built all 20 targets and traditional built 14. On a database set, sharing finished for about 28% less money; a five-run repeat, cut short by a usage limit, showed no difference in the first third of the work. OSO matched the shared library both times.
- **Hints may matter more than rules.** A coordinating "planner" lab with good strategy advice was cheapest in one test; without those hints, among the worst.
- **Where the simulation expects OSO to win:** labs of different strength *and* money following earnings. There, with a large gap between strong and weak labs, it gains +0.4 to +3.0 targets of 23 over sharing alone; with a smaller gap it gains nothing. With equal money it loses. This rests on guessed settings.
- **The simulation's limit cases:** on easy graphs sharing is cheaper but gets no further. Total flow-back (α = 0) backfires: 54% of the money is wasted, against 31 to 37%.

## 5. What is still open

- **The test the simulation picked for OSO has no result in the records yet.** That test is strong and weak labs, with money following earnings, on a medium-size SQL coding set. The first try was void because of a fault in the code runner. The second was stopped because 12 runs at once overloaded the machine. A rerun, one repeat at a time, was set up on 13 December. The same design on a new Lean set has had no model run.
- **Making flow-back felt by labs** (#43), so a test can show whether it changes their choices.
- **Trust in the test setup.** A string of setup faults, since fixed, voided or changed results. In earlier runs about 23% of model replies hit the length limit and gave no answer, roughly 39% of the money spent.
- **Breadth.** Results come mostly from two cheap models, on small problem sets the team wrote. No coding comparison has repeats yet, and no problems written by others have been used.

## 6. What this means for a benchmark of coding-agent coordination

- **The setup already compares coordination rules:** the same agents, budget and checker under different rules (working alone, a shared library, credit flow-back, a planner), with machine-checked results counted against money spent.
- **Sharing is the one rule with a clear benefit so far.** Credit and funding rules have shown nulls or harm.
- **Cautions learned here:** agents may ignore the rules they are told, and hints can outweigh rules. Small sets hit a ceiling. Runs differ widely, so single runs mislead. Harness faults and an overloaded machine voided comparisons. Replies cut off at the length limit ate much of the money, which matters for any per-token measure.
- **Reusable pieces:** layered coding sets on shared hidden parts, checked by hidden tests, with a size limit per function so agents need each other's helpers.

---

## Claims to check

For the Implementation Lead. Paths are relative to `/home/user/experiment` unless absolute. The PM strips this section before the client sees the page.

1. OSO began 2017, dormant from 2020, restarted October 2026: `/home/user/OSO/README.md` lines 5-7; `/home/user/OSO/docs/design-v1.md` line 13. **Verdict:** ✓ checked.
2. Mechanisms (idea graph, link weights, α set by community, flow-back formula, validation by randomly drawn validators, configurable review with ratings that keep updating): `/home/user/OSO/docs/design-v1.md` lines 107-125 (idea, α, edges and weights), 141-153 (mechanisms 2, 3 and 5). **Verdict:** ✓ checked (design-v1 lines 107-153).
3. Traditional = α 1, β 0; one model covers both: `README.md` line 9; β definition `README.md` line 13. **Verdict:** ✓ checked.
4. Simulation uses guessed settings, shows how rules play out, not that they work: `README.md` line 13; `docs/design.md` line 47. **Verdict:** ✓ checked.
5. Finding vs lead definition: `docs/findings.md` line 3; `docs/design.md` lines 49-56. **Verdict:** ✓ checked. "Usually 5 or more runs, with a 95% range" is the Storyteller's gloss, true of the AI findings (the simulation money ratio has no range); left.
6. Simulation: traditional needs 3.5× to 5.7× the money to solve half the targets, mostly repeated work: `docs/findings.md` line 7; `README.md` line 29. **Verdict:** ✓ checked.
7. Shared library 13.0, traditional 11.4 of 14, +1.6 (range +0.9 to +2.3), 5 runs per setup, fixed budgets: `docs/findings.md` line 24; `docs/ai-agent-results.md` section 4ag (line 713). **Verdict:** ✗ fixed: in 4ag the measure fixed in advance was work to the 12th target ($1.48 vs $3.35, −$1.86, range −3.05 to −0.68), not targets; the body now leads with it and calls targets secondary and near a ceiling. Targets numbers ✓ (results/community/qrm3-lookup-1f).
8. Earlier same comparison gave a similar gap (12.8 vs 11.4, +1.4, +0.5 to +2.3): `docs/findings.md` line 22 (4ae, line 681 of `docs/ai-agent-results.md`). **Verdict:** ✓ checked (results/community/qrm3-fixed-1b); "an earlier run" changed to "an earlier set of runs" (it was 5 runs per setup).
9. Simulation: agents share 24% at α 1, 66% at α 0.2; called OSO's central claim: `docs/findings.md` line 8; `README.md` line 21. **Verdict:** ✓ checked.
10. AI labs published 99-100% at every α (10 runs per setup): `docs/findings.md` line 42. **Verdict:** ✓ checked (results/community/lean-m3). Note ai-agent-results TL;DR says 98-100%; findings.md and the result say 99-100%.
11. Reward off: 58% at α 1, 93% at α 0.2, difference +35 points, range −18 to +87: `docs/findings.md` line 48. **Verdict:** ✓ checked (results/community/lean-m3-off).
12. OSO vs shared library: +0.4 over 20 runs (−0.1 to +0.9): `docs/findings.md` line 17; +0.0 when labs may stop: line 18; −0.4 on QR (−1.1 to +0.3): line 24. "No clear gain in any AI test": `docs/ai-agent-results.md` line 16; `README.md` line 39. **Verdict:** ✓ checked (lean-main-b, lean-part-a, qrm3-lookup-1f). Also true of 4ae (−0.6) and 4ac (−2.6, a loss).
13. About 2,500 turns a setup, no lab mentioned bounties, earnings or flow-back; OSO ran as shared library: `docs/findings.md` line 28; GitHub issue #43 (open, title "Labs ignore the bounty rule: make flow-back something labs can feel", fetched via `gh api`). **Verdict:** ✓ checked; issue #43 open with that title (gh api, 14 Dec). "In one recent series" is accurate; 4z, 4ab and 4ac also found no lab mentioning flow-back.
14. Money follows earnings: traditional 10.2, shared 6.4, OSO 3.8 of 14; OSO − shared −2.6 (−5.1 to −0.1); sharing labs rarely tried targets; order reverses with fixed budgets: `docs/findings.md` line 26 (4ac, `docs/ai-agent-results.md` line 651). "Half of each round's money" = f 0.5: `docs/findings.md` line 22 ("6.4 with f 0.5"). **Verdict:** ✗ fixed: "below by −2.6" double negative; added the source's own caveat (4ac): the range only just excludes zero and the gap goes with one milestone (4 of 5 vs 1 of 5 runs, a split chance gives about 1 time in 5). Numbers ✓ (results/community/qrm3-follow-2); f 0.5 = half split equally, half by earnings ✓ (4aa).
15. Flow-back goes with about twice as many lemmas, no more targets: `docs/ai-agent-results.md` line 17; `README.md` line 39. **Verdict:** ✓ checked.
16. Small SQL set: shared and OSO 20 of 20, traditional 14 of 20, one run each; traditional's 14 held after a harness fix: `docs/ai-agent-results.md` section 4af (lines 700-711); `results/community/code-sql-haiku-2/`, `results/community/code-sql-haiku-2-trad-fixed/`. **Verdict:** ✓ checked (both result folders: 14, 20, 20; 14 again after the fix).
17. Database set: sharing about 28% less money ($1.86 vs $2.58), OSO $1.84, one run each: `docs/findings.md` line 29. **Verdict:** ✗ fixed: added the cut-short five-run repeat (4ab, findings.md line 29): level at $1.20 of work a run, neither confirming nor contradicting the 28%. Numbers ✓ (results/community/code-db-haiku-1; 1.86/2.58 = 28% less).
18. Planner with good strategy cheapest; without hints among the worst: `docs/findings.md` line 44; `docs/ai-agent-results.md` lines 25 and 28. **Verdict:** ✓ checked (4g).
19. Simulation picks strong and weak labs with money following earnings: +0.4 to +3.0 of 23; loses with equal money; guessed settings: `docs/findings.md` line 11; `docs/ai-agent-results.md` section 4ah (line 732). **Verdict:** ✗ fixed: the gain needs a large skill gap (weak × 0.1); with a smaller gap (× 0.3) OSO − sharing is −0.2 (−0.6 to +0.1) even with money following earnings (4ah table). Added.
20. Easy graphs: sharing cheaper but no further; α 0 wastes 54% vs 31-37%: `README.md` line 37. **Verdict:** ✓ checked.
21. Medium SQL test: first try void (runner fault), second stopped (12 runs at once overloaded the Mac), rerun one repeat at a time set up 13 Dec, no result yet: `src/lean/names.ts` lines 5-7, 127-128; `results/community/code-sql40-haiku-1/summary.md`. No `code-sql40-haiku-3` result folder in `results/community/` as of this writing. **Verdict:** ? partly unverifiable: names.ts and the code-sql40-haiku-1 summary ✓; whether the 13 Dec rerun has since run on the Mac cannot be seen from here (no folder in results/community, no lean/runs). Heading softened to "no result in the records yet".
22. Same design on the new Lean set (nt3) has had no model run: `specs/goals.md` line 15; no nt3 folder in `results/community/`. **Verdict:** ✗ fixed citation only: specs/goals.md line 15 is the benchmark survey, not nt3. The fact holds: ai-agent-results 4ah ("before any paid run on nt3"), no nt3 entry in src/lean/names.ts, only results/sim-nt3 (simulation).
23. About 23% of replies ran out of length, roughly 39% of the money: `docs/findings.md` line 56; `docs/ai-agent-results.md` line 23. **Verdict:** ✓ checked (these were the November DeepSeek runs; "in earlier runs" is right).
24. Setup faults found and fixed, some voiding or changing results: `docs/findings.md` lines 23, 25, 30, 33; `docs/ai-agent-results.md` 4af correction (line 700 section); `code-sql40-haiku-1` summary. **Verdict:** ✓ checked.
25. One cheap model, small team-written sets; no coding comparison with repeats; no outside problems: `docs/findings.md` line 58; `docs/ai-agent-results.md` section 6 item 5 (line 874 on). **Verdict:** ✗ fixed: not one model. The November findings (Spend all, May quit, labs choose, reward off, bigger set, harder targets) used DeepSeek V4.1 Flash labs; December used Claude Haiku. Body now says "two cheap models". Rest ✓.
26. Earlier labs restated the rule in their thinking: `docs/findings.md` line 46. Mostly one cheap model (others in a few runs): `docs/findings.md` lines 15, 21. **Verdict:** ✓ checked for the restating (findings.md line 46, a lead from 148 runs); those were the earlier DeepSeek labs, so the body now says "(a different model)". The "mostly one cheap model" part was wrong: see 25.
27. Small sets hit a ceiling: `docs/ai-agent-results.md` 4af "both at the ceiling"; runs differ widely: section 4ai ("the two medium runs got 9 and 31 targets", line 775 on). **Verdict:** ✓ checked.
28. Coding sets built in layers on hidden shared parts, size limit per function: `docs/ai-agent-results.md` line 702; `docs/findings.md` line 31; `HANDOFF.md` 2026-12-02 entry (size limit). **Verdict:** ✓ checked (HANDOFF 2026-12-02 21:42 entry; code/README.md sql set).


Not in the list, checked by the Implementation Lead: "Sharing is the one rule with a clear effect" changed to "clear benefit" (the funding rule had a clear effect: harm). Judgment calls left as written: "The checker stands in for validation. Peer review itself is not tested" (an inference, no source says it); placing "labs ignored the rule" under the findings heading (4x is an observation, not a finding); "The clearest AI result for sharing so far" (editorial).
