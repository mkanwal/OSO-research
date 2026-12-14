# OSO experiment: story record

**Owner:** Storyteller (reports to the PM). The story of anything the project tells people: the audience, the arc, the current text and why each choice was made. Every claim is checked by the Implementation Lead before the client sees it; drafts reach the client as decision cards before anything is built.

## OSO overview (`docs/oso-overview.md`), first draft 2026-12-14

**Status:** draft; its "Claims to check" section goes to the Implementation Lead, and the PM strips it before the client sees the page.

**Audience:** Max (client, CEO). He is starting his own thread, a benchmark for orchestrating coding agents, and is not building on the colleague's experiment. He asked for "a high level overview/summary of the OSO design and where results stand thus far" (goals-1, first priority). He needs an on-ramp, not a history: about five minutes, under 1,500 words.

**Arc:**
1. The point first, in one sentence: sharing helps; flow-back has not shown a gain on top; with money following earnings, sharing did worse.
2. What OSO is and its one bet. This sets up the question the results answer.
3. How the design works: five mechanisms only (idea graph, sharing at once, α flow-back, money follows earnings, validation and review). Traditional is one setting of the same rules, which makes the comparisons readable.
4. How it is tested: a three-row table (traditional, shared library, OSO). It sets up the two gaps every result is read against: sharing, and OSO's own addition.
5. Results sorted by strength and direction: findings for sharing, nulls for flow-back, a finding against OSO, then leads. This pays off the setup.
6. What is open, then what it means for his benchmark. That section only links known results and lessons to his aim; it makes no new claims.

**Why these choices:**
- **Point first, results against OSO given equal weight.** This is the role's rule, and he is deciding whether OSO's mechanisms belong in his benchmark. Hearing about the null and the reversal late would mislead him.
- **Findings and leads kept apart, with the project's own definitions.** Many results come from one run per setup.
- **No model names and no task numbers.** This is the brief's rule. "One cheap model" carries the limit without the name.
- **Leads chosen for his aim:** the planner and hints lead, the coding sets, and the money lost to cut-off replies. These bear on orchestration and efficiency per token.
- **Left out:** OSO tokens, minting, ownership, the blockchain and the roadmap (not needed for his question); older Lean results that newer runs superseded; void runs' numbers (the void sql run's 38/28/20 are not quoted, because it was void).

**Where sources disagree (flagged to the PM):** `README.md` result 7 calls sharing over traditional "leads, not yet findings", while `docs/findings.md` lists it as a finding (4ae, 4ag). The overview follows the findings page. `docs/findings.md` (last updated 2026-12-10) has no entry for the sql coding runs. Those claims come from `docs/ai-agent-results.md` 4af and 4ai and from `src/lean/names.ts`.
