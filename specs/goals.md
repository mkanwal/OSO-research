# OSO experiment: goals and priorities

**Owner:** Problem Expert. The "what and why" of the project. Confirmed items name the decision they come from; everything else is a proposed default until the client confirms it.

**State of this file (2026-12-14):** first draft, written before the first goals conversation. **Nothing here is confirmed yet.** Every item is a proposed default, grounded in the project's records (section 6). The questions that settle them are on the card set `goals-1` (`docs/cards/goals-1.cards.json`); each open question in section 5 names its card. When the client answers, the Problem Expert marks each item Confirmed with the deck id, or rewrites it.

## 1. Goal

**Proposed.** Find out, with fair tests that anyone can check and rerun, whether OSO's two rules get research further for the same money than traditional rules: (1) share every idea as soon as it is found, and (2) let credit flow back to the work an idea built on (flow-back, set by α). Test them two ways with one design: a simulation, to see how the rules play out and which conditions matter, and AI models doing real, machine-checked work (proofs that Lean checks, and code that hidden tests check), to see what real agents do. Report what is found in plain words, results against OSO as plainly as results for it, and never more strongly than the runs allow (the simulations use guessed settings; most AI comparisons have one to five runs a setup). The answer feeds OSO's own design: whether flow-back is worth what it costs, and what α to set (the parent design leaves the default α open).

**Where things stand, from the records (not a goal, the starting point):**
- **Sharing at once:** the clearest result so far. On quadratic reciprocity with 13 milestones, four labs of one cheap model, 5 runs per setup, fixed budgets: shared library 13.0 targets of 14, traditional 11.4 (+1.6, 95% range +0.9 to +2.3), measure fixed in advance. Coding (sql set, one run a side) points the same way (20 of 20 against 14).
- **Flow-back on top of sharing (OSO's own rule):** no clear gain in targets proved in any AI test yet. It goes with more lemmas (a lead, repeated, but never the measure fixed in advance). Labs mostly ignore the bounty rule (#43).
- **Money following earnings:** on the same QR set and labs, working alone did best (traditional 10.2, shared 6.4, OSO α 0.2 3.8; a finding against OSO as tested).
- **The one setup the simulation picks for OSO:** labs of different strength, with money following earnings (simulation, guessed settings: OSO α 0.2 beats sharing only by +0.4 to +3.0 targets of 23; with equal money it loses). Its real test (sql coding set, medium size, 2 strong and 6 weak labs, 5 runs per setup, design fixed in advance) has not produced a result: the first try was void (a code-runner fault), the second was stopped (12 runs at once overloaded the Mac) and is to be rerun one repeat at a time. The same design on the new number theory set in Lean (nt3) has had no model run yet.

## 2. Goals by horizon

### Short term (next few weeks)

1. **Proposed.** Get a clean result from the planned strong-and-weak-labs comparison on the sql coding set (medium size): traditional, sharing only and OSO α 0.2, 5 runs per setup, run one repeat at a time so the Mac and the subscription are not overloaded. The design and measure are already fixed (the second medium-size sql run, `code-sql40-*`, in `src/lean/names.ts`). This is the first test aimed squarely at the condition where the simulation says flow-back should matter.
2. **Proposed.** Decide how to treat #43 (labs ignore the bounty rule) for that run: the proposed default is to run now, because with money following earnings flow-back works through the money labs receive whether or not they read the rule; a small side test of showing labs their earnings can follow.
3. **Proposed.** Bring the records up to date before anything is shown outside the team: `HANDOFF.md`'s newest entry is 2026-12-03, ten days and about 80 pull requests behind; the README's results header still calls sharing-versus-traditional "leads, not yet findings", while the findings page lists it as a finding; neither the README nor the findings page mentions the sql coding runs (4af, 4ai) or the void and stopped sql40 runs; the site needs its manual rebuild.
4. **Proposed.** Write down the money rules for AI runs (section 3, priority 4, and card `budget`), so runs do not wait on a question each time.

### Mid term (about one to three months)

1. **Proposed.** A clear answer, at the agreed bar (card `bar`), to the question the project has not yet answered: **does flow-back add anything beyond plain sharing**, under the conditions most likely to show it (labs of different strength, money following earnings), in two subjects: coding (sql) and Lean (nt3).
2. **Proposed.** If that answer is "no gain found", say so plainly and stop searching for new conditions (card `stop-rule`); if "gain", repeat it on a second model or set before calling it OSO's result.
3. **Proposed.** A plain write-up of everything found, for and against, aimed at the audience the client picks (card `purpose`), including what it means for α in OSO's design (flow-back must not be total: at α 0 the simulation wastes 54% of the money; the AI tests have not yet told different α values apart).
4. **Proposed.** The demo the experiment's design names as its last phase (both societies' graphs growing side by side, the scaling charts, replayable from logs), only once its audience is set.

### Long term

1. **Proposed.** Evidence that OSO's design can lean on: whether, where and how much each of OSO's two rules helps, on problems written by others rather than by the team, with more than one model, rerun by people outside the team (the "Take part" lanes, starter issues #41 and #42).
2. **Proposed.** The experiment keeps serving OSO's milestones: it informs the flow-back and α rules of the v1 protocol (OIP-14; milestone M1) and, later, whether flow-back returns value once real money flows (milestone M5, funding engine).
3. **Proposed.** Open, funded and public: runs streamed live, every dollar on the public ledger, and experiments funded by pledges once payments open.

## 3. Priorities (ranked)

1. **Proposed. Fair tests before more tests.** No result is quoted until its measure was fixed before the run, its harness checks passed, and it has the agreed number of runs. Why first: the records show a long run of faults that changed or voided results (the lang set's missing rules, the library fault, the budget shown in dollars, traditional's publishing fault, the sql40 runner fault, the overloaded Mac).
2. **Proposed. OSO's own rule over the settled one.** Sharing at once already has a finding behind it; flow-back has none. New paid or long runs go to the flow-back question first.
3. **Proposed. Results against OSO reported as plainly as results for it.** Already the project's rule (CONTRIBUTING, findings page); kept as a priority because the audience may be OSO's own pitch.
4. **Proposed. Cheapest money first.** Runs on the Claude Code subscription or a Codex login (no extra cash, limited by usage windows and the Mac) before runs paid by the token (OpenRouter); any cash spend beyond the cap the client sets asks first.
5. **Proposed. Records the team and the public can trust.** Findings page, README header, handoff notes and site kept in step with results, in plain words.
6. **Proposed. Outside participation after a clean answer.** Starter issues, the shared Erdős run and pledges keep running, but get team time only after items 1 to 5.

## 4. Out of scope / not now

- **Proposed.** New problem sets before the current ones give a clean answer (the sql sizes and nt3 are built; db is superseded by sql; lang is too easy).
- **Proposed.** More simulation features beyond what is needed to choose or check the next AI run.
- **Proposed.** Reruns of older, superseded runs (the 8-target Lean set, the QR runs before fair prompts).
- **Proposed.** Large runs paid by the token while the subscription route works.
- **Proposed.** Claims about real research fields, real money or tokens: the simulations use guessed settings, and the AI tests use small, team-written problems.
- **Proposed.** Growing the shared Erdős run beyond keeping it working: it is a demonstration of coordination, not a controlled test.

## 5. Open questions for the client

Asked on card set `goals-1`:

1. What is the experiment's answer mainly for: OSO's own design (whether flow-back is worth it, what α), a paper others can check, or the OSO pitch? Card `purpose`.
2. What is the top priority for the next few weeks? Card `next-focus`.
3. May flow-back comparisons run now, while labs still ignore the bounty rule (#43)? Card `run-before-43`.
4. What money may AI runs use without asking: subscriptions only, a monthly cap, or approval per comparison? Card `budget`.
5. What bar must a result meet before it is called OSO's result? Card `bar`.
6. If flow-back keeps showing no gain over plain sharing, when do we stop looking and report "not found"? Card `stop-rule`.

Not on a card yet (for a later set, or the PM may ask in chat):

7. Is there a date or event the result is needed by? The experiment's design lists "audience and deadline for the demo" as open. Proposed default: no date; the answer is ready when it meets the bar.
8. Do the standing rules given in earlier sessions still hold under the firm (results pushed at once; any spend over $5 needs an OK; master changed only by pull request)? They are in the handoff notes, not in the decision log.
9. Who else works on this, and on what? The design lists "who builds what (Abinash, Bikrant)" as open.
10. Should long runs move off the Mac (offered on 2026-11-24 and never answered: paid runs on GitHub Actions)? The latest comparison was stopped because 12 runs at once overloaded it.

## 6. Sources

- **Goal, the two rules, two methods, "simulations with guessed settings":** `README.md` (question, "Results so far" header); `docs/README.md`; `docs/design.md` (question, hypothesis, "what the simulation cannot show", validity, phases).
- **Sharing finding, +1.6 (range +0.9 to +2.3):** `docs/findings.md` and `docs/ai-agent-results.md` section 4ag (and 4ae).
- **Flow-back: no clear gain, more lemmas:** `docs/flow-back.md` summary table; `docs/ai-agent-results.md` TL;DR; `README.md` result 7.
- **Labs ignore the bounty rule:** GitHub issue #43; `docs/findings.md` (4x); `HANDOFF.md` 2026-12-03 open thread 2.
- **Money following earnings, traditional best:** `docs/findings.md` (4ac).
- **Simulation's pick (strong and weak labs, money following earnings):** `docs/ai-agent-results.md` section 4ah; `results/sim-nt3/`.
- **sql40 runs void and stopped, "rerun one repeat at a time", $0.75 a lab, 8 labs, $6 a setup:** the first medium-size sql run's summary in `results/community/` (folders `code-sql40-*`); `src/lean/names.ts` (the two `code-sql40-*` run entries); pull requests #148 to #150.
- **sql coding results and calibrations:** `docs/ai-agent-results.md` sections 4af and 4ai; `code/README.md`.
- **nt3 built, no model run:** `lean/README.md` ("The number theory set"); no nt3 folder in `results/community/`.
- **db superseded, lang too easy:** `HANDOFF.md` 2026-12-03; `docs/findings.md` (4y, 4z); `code/README.md`.
- **Records out of date:** `HANDOFF.md` (newest entry 2026-12-03); closed pull requests #68 to #150 (2026-12-03 to 12-13); `README.md` result 7 against `docs/findings.md`; `docs/findings.md` and `README.md` have no sql coding entry.
- **List of faults found (priority 1):** `docs/findings.md` (lang set, library fault, budget shown in dollars, traditional publishing fault in 4af); the `code-sql40-*` summaries in `results/community/`; `src/lean/names.ts` (the `code-sql40-*` entries).
- **Money:** `HANDOFF.md` 2026-11-26 ("only spending > $5 needs OK"), 2026-11-27 (OpenRouter $422.79 used of $450, credit $22.72), 2026-11-29 (credit $7.13); `CONTRIBUTING.md` (subscription and Codex labs: no API key, budgets counted at list price; usage limits); `docs/ai-agent-results.md` 4ab (5-hour usage limit cut runs short); `ledger.md` (empty; payments not open yet); `.github/ISSUE_TEMPLATE/pledge.yml`.
- **Bar for a claim (finding vs lead, 5 runs, 95% ranges):** `CONTRIBUTING.md` "Experiments"; `docs/design.md` "Validity"; `docs/findings.md` header.
- **α in OSO's design, milestones M1 and M5, "reached when shown, not on a date":** `/home/user/OSO/docs/design-v1.md` (core concepts α, open questions "Default α", north star and milestones, near-term roadmap); `/home/user/OSO/docs/img/milestones.png`; `/home/user/OSO/docs/demo-model.md` (the experiment's spec moved here: the experiment is the "OSO v1 demo").
- **α 0 wastes 54% of the money; α values not told apart:** `README.md` result 6; `docs/flow-back.md` ("Does the size of α matter? Not told apart").
- **Demo phase, open decisions (audience and deadline, budget and runs, models, who builds what):** `docs/design.md` "Phases and open decisions".
- **Outside participation:** `CONTRIBUTING.md`; `shared-run/README.md` ("a demonstration of decentralized coordination, not a controlled experiment"); GitHub issues #41, #42.
- **Running off the Mac (offered, unanswered):** `HANDOFF.md` 2026-11-24 open thread 3.
