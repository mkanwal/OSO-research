// A community of real agents racing on the Lean problem set, under traditional or OSO rules, on the
// same budget (specification, sections 2 to 5, with real agents and Lean as the success oracle).
//
// Each round, every agent with budget left takes one action: prove a target, or state and prove a new
// lemma of its own. Lean checks every proof against the library the agent can see, and records exactly
// which library results it used.
//   traditional: lemmas stay private to their author until it proves a target; then the target and the
//                lemmas it rests on are published together, and the author takes the bounty.
//   oso:         every result is published as soon as Lean accepts it; a new result's mint and a
//                target's bounty flow back to the results it used (α, c).
//   shared:      every result is published at once, as under OSO, but nothing flows back: an author
//                keeps its own mint and bounty. The gap to OSO is what value flow adds on its own.
//   independent: nothing is shared; each lab sees only its own results. A target counts when any lab
//                proves it ("best of N"). With one lab and the whole budget, it is the single agent.
//   planner:     lab 1 plans and does not prove: each round it gives every other lab one assignment (a
//                target, or a lemma to state and prove). Results are shared at once and nothing flows
//                back, as in a shared library. A strong orchestration baseline, at the same total money.
// Transcripts are large, so they stay in lean/runs/, out of git.
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { type CheckOptions } from './checker.ts';
import { domainFor, type Domain, type Written } from '../domain.ts';
import { search, statementKey } from './search.ts';
import { candidates as nameCandidates, libraryIndex, resolutions, tokenEstimate, unknownNames, type Known } from './lookup.ts';
import { fitNotes, NOTEBOOK_TOKENS, notebooksFrom, splitNotes } from './notebook.ts';
import { LEAN_DIR, PROBLEM_SETS, type Problems, type Task } from './tasks.ts';
import { OPENROUTER_API, type Chat, type Usage } from './agent.ts';
import { referenceCost } from './prices.ts';
import { runManifest } from './manifest.ts';
import { lineChart } from '../report/figures.ts';
import { writeCard } from '../card.ts';
import { RESULTS_DIR } from '../paths.ts';
import { epochShares } from '../engine/rules.ts';
import { statsByKind } from './labs.ts';

export type Rules = 'traditional' | 'oso' | 'shared' | 'independent' | 'planner';

/**
 * How the Lean runs' rewards compare with the current simulation model (src/engine/version.ts). When
 * MODEL_VERSION changes, compare the rewards here with it, update `gaps`, then set `checkedAgainst`: a test
 * fails until then. Every summary lists the gaps of the options it ran with.
 */
export const LEAN_REWARDS = {
  checkedAgainst: 6,
  gaps: (o: Pick<CommunityOptions, 'knowledge' | 'split'> & Partial<Pick<CommunityOptions, 'follow' | 'epoch' | 'domain' | 'labKinds'>>): string[] => [
    ...(o.domain === 'code' ? ['code runs (since 2026-12-09): a function counts as used only if it ran while the work was checked, a wrapper passes its share to what it wraps, and a set may fold tiny functions into their users and pay every target the same bounty (code/README.md)'] : []),
    o.knowledge === 'off'
      ? 'the knowledge reward is off (the simulation pays 1 per new bit since v5): Lean has no agreed measure of a result\'s new knowledge yet, see docs/design.md'
      : o.knowledge === 'proof-size'
      ? `the knowledge reward is measured by proof size (log2(1 + symbols/${PROOF_UNIT}), at most ${PROOF_CAP}), a stand-in for the simulation's log2(1/p) per new bit; the simulation's prediction for sharing comes from its own fields, not from this problem set with this reward; a lab could pad its proofs, so sizes are checked against runs without the reward`
      : 'a flat mint (1 per new result, easy or hard, flowing back by α), not the knowledge reward per new bit the simulation has paid since v5',
    o.split === 'lines-saved'
      ? 'value flowing back is split by the lines each parent saves (its own proof\'s length in symbols), a stand-in for the work it saves (1/p) in the simulation'
      : 'value flowing back is split by the money spent proving each parent, not by the work a parent saves (1/p) as in the simulation',
    ...(o.follow !== undefined ? [`money follows earnings: the equal part of each ${o.epoch ? 'epoch' : 'round'}'s money goes to the labs that have not passed, not to all labs as in the simulation`] : []),
    ...(o.follow !== undefined && o.epoch ? ['money in epochs: the same rule as the simulation\'s release \'epoch\' (epochShares, src/engine/rules.ts), but a lab takes at most one turn a round, while a simulated agent spends all the money it has at once, so its attempts bunch at the start of each epoch'] : []),
    ...(o.labKinds?.length ? ['labs of different strength: a lab\'s strength here is its model, its reasoning effort and its repairs, and a stronger lab\'s turn costs more; in the simulation a weak lab\'s success chance on hidden lemmas is multiplied by one number (lemmaSkill, docs/equations.md section 4) and every attempt costs the same. Money and rewards follow the same rules on both sides'] : []),
    ...(o.follow !== undefined ? ['money follows earnings: since 2026-12-03 a lab finishes a turn it has started and may owe up to one turn\'s cost, then waits; in the simulation an agent makes only the attempts it can pay for'] : []),
  ],
};
/** A target's bounty: the set's equal bounty if it has one, else 4 at depth 1, doubling with each level. One rule for
 *  the payouts, the summaries and the Live page. */
export const bountyOf = (domain: { bounty?: number }, t: { depth: number }) => domain.bounty ?? 4 * 2 ** (t.depth - 1);
/** Rules under which a result is public as soon as Lean accepts it. */
export const atOnce = (r: Rules) => r === 'oso' || r === 'shared' || r === 'planner';
/** The flat mint a new result earns (0 with the knowledge reward off or measured by proof size). */
export const mintOf = (o: Pick<CommunityOptions, 'knowledge' | 'mint'>) => (o.knowledge === 'off' || o.knowledge === 'proof-size' ? 0 : o.mint);
/** The knowledge reward by proof size: log2(1 + size / PROOF_UNIT), at most PROOF_CAP. In Spend all the median accepted
 *  lemma had 82 symbols (1.6), C3 35 (0.9), A5 about 1,200 (the cap). On a log scale with a low cap, padding a proof
 *  pays little; the cap equals the smallest bounty, so a lemma never earns more than a target. */
export const PROOF_UNIT = 40, PROOF_CAP = 4;
export { parseLemma, parseReply, proofBody, proofSize } from './reply.ts';
export const sizeReward = (size: number) => Math.min(PROOF_CAP, Math.round(Math.log2(1 + size / PROOF_UNIT) * 10) / 10);
/** A lab's PUBLISH choice: the last line that is only "PUBLISH: yes" or "PUBLISH: no", in any of its replies this turn
 *  (so wording copied from the prompt does not count). Both or neither: no choice. */
export function publishChoice(replies: string[]): 'yes' | 'no' | undefined {
  // The line alone, allowing bold, backticks or a full stop around it.
  const all = replies.flatMap((t) => [...t.matchAll(/^[\s*`]*PUBLISH:\s*(yes|no)[\s*`.]*$/gim)].map((m) => m[1].toLowerCase()));
  return all.at(-1) as 'yes' | 'no' | undefined;
}

export interface CommunityOptions {
  rules: Rules;
  /** One entry per agent: the model it runs on. */
  agents: string[];
  /** Budget per agent, in dollars: what the provider charged (older runs: list prices). */
  budget: number;
  rounds: number;
  repairs: number;
  alpha: number;
  /** Runs before 2026-11-07 only: the share of the flat mint passed to cited results. It now flows back by α. */
  c?: number;
  mint: number;
  /**
   * The knowledge reward: what a new result earns for itself when it is published. 'off' (new runs since
   * 2026-11-06): nothing; only bounties pay, flowing back by α. 'flat-mint': the old flat `mint` per
   * result, `c` of it to the results it cites (runs before 2026-11-06, which have no such field).
   * Why off for now, and how it could be measured later: docs/design.md, "The knowledge reward in Lean".
   */
  knowledge?: 'off' | 'flat-mint' | 'proof-size';
  /** Who decides when a lemma is published: the rules (default), or each lab, result by result ('choose': a kept
   *  lemma stays private until its author proves a target that rests on it; targets are always published). */
  publishing?: 'rules' | 'choose';
  /** How value flowing back is split among the results a proof used: by the lines each saves (its own proof's
   *  length in symbols; runs from 2026-11-08), or by the money spent proving it (earlier runs, which have no such field). */
  split?: 'lines-saved' | 'cost';
  /** What budgets count: tokens at the model's reference price (prices.ts; runs from 2026-11-17), or what the
   *  provider charged (earlier runs, which have no such field). */
  pricing?: 'reference' | 'charged';
  /** OpenRouter companies allowed to serve the calls (tags such as 'deepinfra/fp8'), so the served model stays
   *  the same through a run; none: any within the price cap. */
  providers?: string[];
  /**
   * Money follows earnings, as in the simulation (docs/equations.md, section 5): the funder releases the money
   * round by round, the same amount each round (all labs' money / rounds); a share 1 − follow of it is split equally
   * among the labs still working, a share `follow` by their recent earnings (0.7 old, 0.3 this round). Unspent money
   * carries over. Not set: each lab has its own fixed budget for the whole run (runs before 2026-11-08).
   */
  follow?: number;
  /**
   * With `follow`: the money is released in this many epochs, equal blocks of the rounds, instead of round by round
   * (2026-12-06). The total stays budget × labs; each epoch's part (the total / epochs) is released at the start of
   * its block, none after the last. Epoch 1 is split equally among the labs still working; each later epoch a share
   * 1 − follow equally and a share follow by what each lab earned in the epoch before (epochShares, shared with the
   * simulation). Unspent money carries over.
   */
  epoch?: number;
  /** May a lab stop early by passing (default yes)? No: every lab works until its money or the rounds run out,
   *  so setups are compared at the same money spent; a pass then only skips that turn. */
  /** Planner rules: the planner gets no strategy advice and no report of what failed, so it has the same information as the labs. */
  plainPlanner?: boolean;
  /** What labs are told to aim for (runs from 2026-11-24; default 'earn'). 'earn': earn as much as they can, with the
   *  bounty and reward rules and their earnings shown. 'prove': prove as many targets as the community can; no bounty,
   *  reward or earnings is mentioned (rewards are still counted). Separates the instruction from the reward. */
  aim?: 'earn' | 'prove';
  /** Whether a lab sees its own earnings each turn (default yes). No: the rules are stated, the numbers are not shown. */
  earningsShown?: boolean;
  mayStop?: boolean;
  effort: 'low' | 'medium' | 'high';
  /** Allow grind (only for the stand-in agents, whose reference proofs use it). */
  allowGrind?: boolean;
  /** Each lab's persona: its name and the instructions its features produce (empty: none). */
  personas?: string[];
  personaNames?: string[];
  /** Posted conjectures: intermediate results the community wants proved, each with a small bounty (by public id). */
  conjectures?: string[];
  /** Post only these targets (by public id); the set's other targets are not shown to the labs. Unset: every target. */
  only?: string[];
  conjectureBounty?: number;
  /** The targets the result is judged on (public ids); all if empty. */
  counted?: string[];
  /** Ask each lab for one small lemma a turn, not a plan of the whole proof (fix for replies cut off on hard steps, 2026-11-25). */
  smallSteps?: boolean;
  /** Show each lab the most recent failed tries it can see (statement, lab, why), up to this many; 0 or unset: none. */
  showFailures?: number;
  /** Show only the newest N library results in each turn's prompt, and let labs search the rest by words
   *  (ACTION: search, up to 3 a turn; src/lean/search.ts); unset: the whole library, as before. */
  librarySearch?: number;
  /** With librarySearch: half the shown results are the newest, half the ones most related to the lab's last tries. */
  relatedLemmas?: boolean;
  /** A posted target that has failed this many times with no success gets a note in the turn's prompt: how often it
   *  failed and what the checker said last, in full (the list of recent failures shows only its first words). In
   *  test-qrm2-haiku-2 (2026-11-30) four labs made 39 short tries at one target over 60 rounds, each ending on the same
   *  unsolved goal. Counted over the tries the lab can see: every lab's where results are public at once, else its own.
   *  Unset: no note, as in every run before 2026-12-01. */
  stuckNote?: number;
  /** Coding domain: the most code tokens a submitted function's body may have (unset: the set's own limit, if any). */
  maxSize?: number;
  /** A lemma already in the library the lab can cite does not end the turn: the lab is told its name and tries again
   *  (up to 2 times a turn, no repair used). Unset: the turn ends, as before 2026-11-27. */
  retryDuplicates?: boolean;
  /**
   * The harness looks the library up for the labs, with no model call (src/lean/lookup.ts; runs from 2026-12-06):
   * every prompt lists the whole library a lab can cite by name, its own results marked, and the harness pays for
   * those tokens; a proposal already in the library (the same statement, also with other variable names, or a
   * library result with its variables filled in, by the checker) is settled at once, with no further model call that turn, and the lab
   * is reminded at its next turn; a proof that cites a result by another name for it is matched to the library and
   * checked again. Replaces retryDuplicates. Unset: labs see the shown part of the library and search for the rest.
   */
  lookup?: boolean;
  /**
   * Each lab keeps a notebook of its own (src/lean/notebook.ts, docs/lab-notebook.md): a reply may end, after its
   * code block, with a line that starts with NOTES: and then the lab's notes, up to the end of the reply. The notes
   * replace the lab's whole notebook; a reply without the block leaves it as it is. The harness shows a lab its
   * notebook at the start of each of its turns, and to no other lab, under every rule. No extra model call. The lab
   * pays for it like the rest of its prompt and reply: nothing of it is booked as coordination. Each reply that set
   * the notebook records it in the transcript; the result holds the final notebooks. Unset: no notebook, and
   * prompts exactly as before.
   */
  notebook?: boolean;
  /** With notebook: the most tokens a notebook may have (600 when unset; counted as in src/lean/lookup.ts). Of longer
   *  notes the first lines that fit are kept, and the lab is told at its next turn that the rest was dropped. */
  notebookTokens?: number;
  /**
   * A lab is told what its budget buys: beside the dollars left, about how many more turns that is at what its turns
   * have cost so far (runs from 2026-12-06). Before, labs saw only dollars and took them for almost nothing: with
   * more than half their money left they said the budget was nearly gone in 8 to 16% of turns, and most of those
   * turns ended in a proof with `sorry` (docs/ai-agent-results.md, section 5). Unset: dollars only.
   */
  budgetTurns?: boolean;
  /** Coordination is free to the lab: a reply that only searched the library does not count against its budget. The
   *  harness pays; recorded as the action's coordCost (and its tokens as coordUsage). Labs pay for every reply that
   *  tries a proof, including the one after being told a lemma is already there: that is work, the same in every setup
   *  (until 2026-11-28 that reply was free, which booked shared and OSO labs' work as coordination). Unset: every reply counts. */
  freeCoordination?: boolean;
  /** With freeCoordination: the output tokens of a search reply the harness pays for (the search line itself; 100 by
   *  default from the CLI). Output beyond that is the lab thinking before it searches, which is work: the lab pays, as
   *  in every other reply. Unset: the whole search reply is free, as before 2026-11-28 (qr-4: search replies averaged
   *  1,700 to 3,000 output tokens, and the setups that searched twice as often got twice the free thinking). */
  freeSearchTokens?: number;
  /** The subject the labs work in (src/domain.ts). Unset: Lean, as in every run before the harness was split from it. */
  domain?: string;
  /** Which problem set: the main 8 targets (default) or those plus the harder targets (see lean/reference-dag-hard.md). */
  problems?: Problems;
  /** Enforced persona features, per lab: repairs per action, reasoning effort, and whether it sees others' results. */
  repairsByLab?: number[];
  effortByLab?: ('low' | 'medium' | 'high')[];
  reuseByLab?: boolean[];
  /** Labs of different strength (`--labs strong,strong,weak,weak`, src/lean/labs.ts): each lab's kind, and what each
   *  kind used means (model, effort, repairs). The settings themselves are in agents, effortByLab and repairsByLab. */
  labKinds?: string[];
  kinds?: Record<string, import('./labs.ts').LabKind>;
}

/** What is wrong with a run's settings, so a bad run stops before it spends anything (empty: fine). */
export function checkOptions(o: CommunityOptions): string[] {
  const bad: string[] = [];
  const num = (name: string, x: unknown, ok: (v: number) => boolean, want: string) => { if (typeof x !== 'number' || !Number.isFinite(x) || !ok(x)) bad.push(`${name} must be ${want} (got ${String(x)})`); };
  const oneOf = (name: string, x: unknown, xs: readonly string[]) => { if (x !== undefined && !xs.includes(String(x))) bad.push(`${name} must be one of ${xs.join(', ')} (got ${String(x)})`); };
  if (!o.agents.length || o.agents.some((m) => !m.trim())) bad.push('agents must name at least one model, with no empty names');
  num('budget', o.budget, (v) => v > 0, 'a positive number of dollars');
  num('rounds', o.rounds, (v) => Number.isInteger(v) && v >= 1, 'a whole number, at least 1');
  num('repairs', o.repairs, (v) => Number.isInteger(v) && v >= 0, 'a whole number, at least 0');
  num('alpha', o.alpha, (v) => v >= 0 && v <= 1, 'between 0 and 1');
  if (o.lookup && o.retryDuplicates) bad.push('lookup replaces retryDuplicates: set one of them');
  if (o.notebookTokens !== undefined) num('notebookTokens', o.notebookTokens, (v) => Number.isInteger(v) && v >= 1, 'a whole number, at least 1');
  if (o.notebookTokens !== undefined && !o.notebook) bad.push('notebookTokens needs notebook');
  if (o.follow !== undefined) num('follow', o.follow, (v) => v >= 0 && v <= 1, 'between 0 and 1');
  if (o.epoch !== undefined) {
    num('epoch', o.epoch, (v) => Number.isInteger(v) && v >= 1 && Number.isInteger(o.rounds) && o.rounds % v === 0, `a whole number that divides the rounds (${o.rounds})`);
    if (o.follow === undefined) bad.push('epoch needs follow: it says how money released in epochs follows earnings (f)');
  }
  if (o.conjectureBounty !== undefined) num('conjectureBounty', o.conjectureBounty, (v) => v >= 0, 'at least 0');
  oneOf('rules', o.rules, ['traditional', 'oso', 'shared', 'independent', 'planner']);
  oneOf('knowledge', o.knowledge, ['off', 'flat-mint', 'proof-size']);
  oneOf('effort', o.effort, ['low', 'medium', 'high']);
  oneOf('pricing', o.pricing, ['reference', 'charged']);
  oneOf('domain', o.domain, ['lean', 'code']);
  if ((o.domain ?? 'lean') === 'lean') oneOf('problems', o.problems, [...PROBLEM_SETS]);
  oneOf('publishing', o.publishing, ['rules', 'choose']);
  oneOf('aim', o.aim, ['earn', 'prove']);
  if (o.aim === 'prove' && (o.follow !== undefined || o.publishing === 'choose' || o.conjectures?.length)) bad.push('aim prove hides rewards, so it cannot be combined with money following earnings, labs choosing, or conjecture bounties');
  for (const [name, xs] of [['repairsByLab', o.repairsByLab], ['effortByLab', o.effortByLab], ['reuseByLab', o.reuseByLab]] as const) if (xs && xs.length !== o.agents.length) bad.push(`${name} must give one value per lab (${o.agents.length}), not ${xs.length}`);
  if (o.labKinds) {
    if (o.labKinds.length !== o.agents.length) bad.push(`labKinds must give one kind per lab (${o.agents.length}), not ${o.labKinds.length}`);
    for (const k of new Set(o.labKinds)) if (!o.kinds?.[k]) bad.push(`labKinds: kind ${k} is not defined in kinds`);
    for (const [k, v] of Object.entries(o.kinds ?? {})) {
      oneOf(`kind ${k}: effort`, v.effort, ['low', 'medium', 'high']);
      num(`kind ${k}: repairs`, v.repairs, (x) => Number.isInteger(x) && x >= 0, 'a whole number, at least 0');
    }
  }
  if (o.rules === 'planner' && o.agents.length < 2) bad.push('a planner needs at least 2 labs: one plans, the others prove');
  const ids = new Set(domainFor(o).tasks.map((t) => t.publicId));
  for (const [name, xs] of [['only', o.only], ['counted', o.counted]] as const) for (const x of xs ?? []) if (!ids.has(x)) bad.push(`${name}: ${x} is not a target of the ${o.problems ?? 'main'} set`);
  return bad;
}

/** A result in the community's library. */
export interface Entry {
  name: string;
  /** The result's own text, kept where later submissions need it to run (the coding domain: a function's source). */
  work?: string;
  /** Money spent on the action that proved it: the stand-in for how much it contributes to what uses it. */
  cost?: number;
  ns: string;
  signature: string;
  author: number;
  /** Target id, if it is a posted target. */
  target?: string;
  public: boolean;
  round: number;
  publishedRound?: number;
  /** Library results its proof used (names): the list rewards flow back along. */
  uses: string[];
  /** Every library result it needs in order to run, when the domain says that is more than `uses` (code: a wrapper
   *  or a folded tiny function earns nothing, but must be public before what calls it is). Publishing follows it. */
  needs?: string[];
  /** One basic tactic proves it: it may be cited, but it earns no mint. */
  trivial?: boolean;
  /** Posted conjecture id, if it is one. */
  conjecture?: string;
  /** Its proof's length in symbols: the lines citing it saves (how flow-back is split), and the knowledge reward by proof size. */
  size?: number;
  /** When labs choose: what its author chose ('none': no PUBLISH line, so kept private). */
  choice?: 'yes' | 'no' | 'none';
  /** An already published result proves it in one step (a restatement): it earns no knowledge reward. */
  known?: boolean;
}

export interface Action {
  round: number; agent: number; model: string;
  kind: 'target' | 'conjecture' | 'lemma' | 'pass' | 'none' | 'plan' | 'error';
  target?: string; name?: string; signature?: string;
  ok: boolean; reason?: string; turns: number;
  /** The library entry an accepted action created, and the results its proof used. */
  entry?: string; uses?: string[]; /** What it needs to run, when more than `uses` (see Entry.needs). */ needs?: string[];
  /** With freeCoordination: dollars spent on coordination replies, paid by the harness, not counted in `cost`;
   *  coordUsage: their tokens, which are also in `usage`. */
  coordCost?: number; coordUsage?: Usage;
  /** Dollars this action counted against the budget: the provider's charge. Older runs have only listCost. */
  usage: Usage; cost?: number; listCost?: number; spentAfter: number;
  /** The companies that served this action's calls, in order. */
  servedBy?: string[];
  /** Each reply: the model's thinking (saved since 2026-11-07, where the provider returns it), why it ended and its output
   *  tokens (since 2026-11-24; 'length' is cut off), its answer, the proof and Lean's errors. */
  transcript: { reasoning?: string; stop?: string; output?: number; text: string; proof: string | null; errors: string[]; /** A library search (librarySearch) and how many it found. */ search?: string; found?: number; /** Lookup: names the harness matched to the library before the checker accepted. */ resolved?: string[]; /** Notebook: the lab's notebook as this reply set it (after the size limit), and how many of its lines were dropped. */ notebook?: string; notebookCut?: number }[];
  t: number;
}

/** One amount a lab kept: `amount` of the payout `why` (worth `value` in all) that result `from` triggered, kept by result `result` of lab `lab`. */
export interface Payout { round: number; lab: number; result: string; amount: number; why: 'bounty' | 'mint' | 'knowledge' | 'conjecture'; from: string; value: number }

/** List prices from OpenRouter, in dollars per token. */
/** Why a failed model call ends the run, or null if the run should go on. Out of credit, or the Claude
 *  subscription's usage limit (code-db-haiku-2: all 15 runs spent rounds 35 to 300 on such turns): no later call
 *  can succeed until someone acts, and `--continue` carries a stopped run on. */
/** `stopsRun`, worded for this run: a run where money follows earnings cannot be carried on (its funding state is not saved). */
const stopReason = (message: string, opts: Pick<CommunityOptions, 'follow'>) => { const why = stopsRun(message); return why && opts.follow !== undefined ? why.replace('carry on with --continue after it resets', 'this run cannot be carried on (money follows earnings): run this repeat again after it resets') : why; };
export const stopsRun = (message: string): string | null =>
  // The usage limit first: the Codex login's message also offers to "purchase more credits".
  /hit your .{0,40}limit|usage limit reached|rate limit reached/i.test(message) ? `usage limit (${(/You.ve hit your[^"]*/.exec(message)?.[0] ?? message.replace(/^(Claude Code|Codex CLI): /, '')).slice(0, 260)}); carry on with --continue after it resets`
  : /\b402\b|credits/i.test(message) ? 'out of credit'
  : null;

/** A model call that came back with nothing (2026-12-12): an empty reply, "No messages returned from query", a call
 *  cut off by a hook, or one that timed out. Not a lab's answer being refused: that is an ordinary failed turn. */
export const isNoReply = (message: string) => /gave no reply|No messages returned from query|Hook cancelled|timed out/i.test(message);
/** Stops a run when model calls keep coming back with nothing (code-sql40-haiku-2: 12 runs at once overloaded Claude
 *  Code, about half of all turns got no reply, and the rounds ran on without them). Every turn is noted, in the order
 *  turns end: `note` gives why the run should stop, or null. Stops at 8 no-replies in a row, or more than 20% of the
 *  last 50 turns. */
export class NoReplyGuard {
  private recent: boolean[] = [];
  private streak = 0;
  private inRow: number;
  private window: number;
  private share: number;
  constructor(inRow = 8, window = 50, share = 0.2) { this.inRow = inRow; this.window = window; this.share = share; }
  note(noReply: boolean): string | null {
    this.recent.push(noReply);
    if (this.recent.length > this.window) this.recent.shift();
    this.streak = noReply ? this.streak + 1 : 0;
    const n = this.recent.filter(Boolean).length;
    const why = this.streak >= this.inRow ? `${this.streak} model calls in a row` : this.recent.length >= this.window && n > this.share * this.window ? `${n} of the last ${this.window} model calls` : null;
    return why ? `no reply from the model: ${why} came back empty (overloaded machine or provider); run this repeat again when calls work` : null;
  }
}

export async function listPrices(models: string[]): Promise<Record<string, { input: number; output: number }>> {
  const res = await fetch(`${OPENROUTER_API}/models`);
  const data = (await res.json()) as { data: { id: string; pricing: { prompt: string; completion: string } }[] };
  const out: Record<string, { input: number; output: number }> = {};
  for (const m of models) {
    const d = data.data.find((x) => x.id === m);
    if (!d) throw new Error(`OpenRouter does not list ${m}`);
    out[m] = { input: Number(d.pricing.prompt), output: Number(d.pricing.completion) };
  }
  return out;
}

const norm = (s: string) => s.replace(/\s+/g, ' ').trim();
/** The first proof of each statement: proving a target or lemma again is work done twice, not building on others. */
export const firstProofs = (library: Entry[]) => { const seen = new Set<string>(); return library.filter((e) => !seen.has(norm(e.signature)) && !!seen.add(norm(e.signature))); };

export class Community {
  opts: CommunityOptions;
  targets: Task[];
  /** Posted conjectures, with neutral ids (K1, K2, …) so the summary names no hidden lemma. */
  conjectures: (Task & { cid: string })[];
  library: Entry[] = [];
  /** Earnings by agent. */
  earnings: number[];
  spent: number[];
  /** Coordination the harness paid for, by agent (freeCoordination): not in `spent`. */
  coord: number[];
  actions: Action[] = [];
  free: Pick<Task, 'name' | 'ns' | 'short' | 'signature'>[];
  problems: Problems;
  /** The subject: its problems, checker, reply format and prompt words. */
  domain: Domain<Task>;
  /** Names the definitions take: a lemma named like one would clash in every later check. */
  reserved: Set<string>;
  /** Money follows earnings: money released to each lab so far, and its smoothed recent earnings. */
  released: number[] = [];
  recent: number[] = [];
  /** Money in epochs: each lab's earnings when the current epoch began, and how many epochs have been released. */
  epochStart: number[] = [];
  epochsReleased = 0;
  /** Money follows earnings: each release (an epoch's, or a round's), with the amount each lab got. */
  releases: { round: number; amounts: number[] }[] = [];
  /** Labs that passed: they stop for the rest of the run. */
  passed = new Set<number>();
  /** Every amount a lab earned, and the payout it came from. */
  ledger: Payout[] = [];
  /** Planner rules: this round's assignment for each lab. */
  plans: string[] = [];
  /** Lookup: what the harness found out for each lab since its last prompt (a proposal that was already there, a
   *  name it matched), shown once at the lab's next turn. */
  notes: string[][] = [];
  /** Notebook: each lab's own notes, as its last NOTES block left them ('' when it has written none). Shown to that
   *  lab only. `notebookCut`: how many lines of that block were dropped for the size limit. */
  notebooks: string[] = [];
  notebookCut: number[] = [];

  constructor(opts: CommunityOptions) {
    this.opts = opts;
    // A run without a problem set is a main-set run (runs from before the option existed).
    this.problems = opts.problems ?? 'main';
    this.domain = domainFor({ ...opts, problems: this.problems }) as unknown as Domain<Task>;
    const tasks = this.domain.tasks;
    this.targets = tasks.filter((t) => t.posted && (!opts.only?.length || opts.only.includes(t.publicId)));
    this.conjectures = (opts.conjectures ?? []).map((id, k) => {
      const t = tasks.find((x) => x.publicId === id);
      if (!t || t.posted) throw new Error(`conjecture ${id} is not a lemma of the problem set`);
      return { ...t, cid: `K${k + 1}` };
    });
    this.earnings = opts.agents.map(() => 0);
    this.spent = opts.agents.map(() => 0);
    this.coord = opts.agents.map(() => 0);
    this.released = opts.agents.map(() => 0);
    this.notes = opts.agents.map(() => []);
    this.notebooks = opts.agents.map(() => '');
    this.notebookCut = opts.agents.map(() => 0);
    this.recent = opts.agents.map(() => 0);
    this.epochStart = opts.agents.map(() => 0);
    this.reserved = this.domain.reserved;
    this.free = this.domain.free;
  }

  bounty(t: Task) { return bountyOf(this.domain, t); }
  solved(id: string) { return this.library.find((e) => e.target === id); }
  provedConjecture(cid: string) { return this.library.find((e) => e.conjecture === cid); }
  /** What agent i can see and cite: everything published, and its own private results. */
  visible(i: number) {
    const reuse = this.opts.rules !== 'independent' && (this.opts.reuseByLab?.[i] ?? true);
    return this.library.filter((e) => e.author === i || (e.public && reuse));
  }
  checkLibrary(i: number): CheckOptions['library'] {
    return [...this.free, ...this.visible(i).map((e) => ({ name: `${e.ns}.${e.name}`, ns: e.ns, short: e.name, signature: e.signature, ...(e.work ? { work: e.work } : {}) }))];
  }
  uniqueName(base: string) {
    const taken = new Set([...this.library.map((e) => e.name), ...this.targets.map((t) => t.short), 'attempt', ...this.domain.freeNames, ...this.reserved]);
    if (!taken.has(base)) return base;
    for (let k = 2; ; k++) if (!taken.has(`${base}_${k}`)) return `${base}_${k}`;
  }

  /**
   * How flow-back from a result is split between the results it used: by each one's contribution, the
   * work it saves (docs/design.md, attribution weights). Measured by the lines it saves: citing it saves writing
   * its proof, so its own proof's length in symbols (earlier runs: the money spent proving it). An equal split
   * when a measure is missing.
   */
  weights(used: Entry[]): number[] {
    const costs = used.map((u) => (this.opts.split === 'lines-saved' ? u.size : u.cost) ?? 0), sum = costs.reduce((a, b) => a + b, 0);
    return costs.every((x) => x > 0) ? costs.map((x) => x / sum) : used.map(() => 1 / used.length);
  }
  /** Pays value v into entry x: it keeps α (all, under traditional rules or if it used nothing); the rest flows to what it used.
   *  Every amount a lab keeps goes into the ledger, with the payout it came from, so earnings can be audited. */
  pay(x: Entry, v: number, why: Payout['why'] = 'bounty', from: Entry = x, round = from.publishedRound ?? from.round, value = v) {
    // A copy of a statement another lab published first: credit goes to the first publisher, as in the simulation.
    const first = (u: Entry) => this.library.filter((e) => e.public && norm(e.signature) === norm(u.signature) && !e.target)
      .sort((a, b) => a.publishedRound! - b.publishedRound! || this.library.indexOf(a) - this.library.indexOf(b))[0] ?? u;
    const used = [...new Set(x.uses.map((n) => this.library.find((e) => `${e.ns}.${e.name}` === n)).filter((e): e is Entry => !!e).map((u) => (u.target ? u : first(u))))];
    const keep = this.opts.rules === 'oso' && used.length ? this.opts.alpha : 1;
    this.earnings[x.author] += v * keep;
    this.ledger.push({ round, lab: x.author, result: x.name, amount: v * keep, why, from: from.name, value });
    if (keep < 1) { const w = this.weights(used); used.forEach((u, k) => this.pay(u, v * (1 - keep) * w[k], why, from, round, value)); }
  }
  /** Publishing a result: its mint (less the cited share under OSO), and the bounty if it is a target. */
  publish(e: Entry, round: number) {
    if (e.public) return;
    e.public = true;
    e.publishedRound = round;
    const used = e.uses.map((n) => this.library.find((x) => `${x.ns}.${x.name}` === n)).filter((x): x is Entry => !!x);
    // A new result's own reward flows back like a bounty (the simulation's α0, equal to α).
    const mint = e.trivial || e.known ? 0 : mintOf(this.opts);
    if (mint) this.pay(e, mint, 'mint');
    // The knowledge reward by proof size: only for what is new, so nothing if a lab published the same statement first.
    const first = !this.library.some((x) => x !== e && x.public && norm(x.signature) === norm(e.signature));
    if (this.opts.knowledge === 'proof-size' && !e.trivial && !e.known && first && e.size) this.pay(e, sizeReward(e.size), 'knowledge');
    // A target pays once: a lab's private duplicate published later (inside a bundle) earns nothing for it.
    if (e.target && !this.library.some((x) => x !== e && x.public && x.target === e.target)) this.pay(e, this.bounty(this.targets.find((t) => t.publicId === e.target)!), 'bounty');
    if (e.conjecture && !e.trivial) this.pay(e, this.opts.conjectureBounty ?? 1, 'conjecture');
  }
  /** Publishing with the author's own private results it rests on (traditional rules, and a lab's PUBLISH: yes),
   *  so nothing public rests on hidden work. Another lab's private results are never published by it. */
  publishBundle(e: Entry, round: number) {
    const seen = new Set<string>();
    const walk = (x: Entry) => {
      for (const n of x.needs ?? x.uses) {
        const u = this.library.find((y) => `${y.ns}.${y.name}` === n);
        if (u && u.author === e.author && !seen.has(n)) { seen.add(n); walk(u); }
      }
      if (!x.public) this.publish(x, round);
    };
    walk(e);
  }

  systemPrompt(i: number): string {
    const o = this.opts, M = mintOf(o);
    // One template for every setup: the same three lines, each stating one rule, so the setups' prompts differ only
    // where their rules do (runs before 2026-11-07 used freer wording per setup; see docs/lean-experiment.md).
    const name = o.publishing === 'choose' ? 'labs choose what to publish' : { independent: o.agents.length === 1 ? 'one lab' : 'independent labs', planner: 'with a planner', shared: 'shared library', traditional: 'traditional rules', oso: 'OSO rules' }[o.rules];
    const seeing = o.publishing === 'choose'
      ? 'You choose, for each lemma you prove, whether to publish it now: then every lab can see it and build on it. Or keep it private: only you can see and use it. A kept lemma is published when you prove a posted target that rests on it; if you never do, it is never published and earns nothing. Publishing a lemma also publishes your kept lemmas it rests on. Targets are always published. When you prove a lemma, end your reply with a line that says only PUBLISH: yes, or only PUBLISH: no.'
      : o.rules === 'independent'
      ? o.agents.length === 1 ? 'You work alone, with the whole budget; your results go into your own library.' : 'Labs work separately: you see only your own results, and no lab sees yours.'
      : o.rules === 'traditional'
      ? 'Lemmas you prove stay private to you; other labs cannot see or use them, and you cannot see theirs. When you prove a posted target, it is published together with every lemma it rests on.'
      : 'Every result you prove is published at once, and every lab can build on it immediately.';
    const flow = o.rules === 'oso' && o.alpha < 1
      ? `When value reaches a result (a target's bounty, or value flowing back from later work), its author keeps ${o.alpha * 100}% and the rest flows back to the results it used, and on down.`
      : "A target's bounty goes to the lab that proves it. Nothing flows back to the results it used.";
    const own = o.knowledge === 'proof-size'
      ? `When a result is published, it earns up to ${PROOF_CAP}, more for a longer proof, if it is new: no lab has published it, or a result that proves it in one step, before${o.rules === 'oso' && o.alpha < 1 ? '. This flows back in the same way' : '. Its author keeps it'}.`
      : M ? `A new result earns its author a mint of ${M}${o.rules === 'oso' && o.alpha < 1 ? ', which flows back in the same way' : ''}. It is new if no lab has published it, or a result that proves it in one step, before.` : 'A new result earns nothing by itself.';
    const planner = o.rules === 'planner' ? '\n- Lab 1 is the planner: it does not prove anything; each round it gives every other lab an assignment, to bring the targets within reach together. Follow your assignment unless it is clearly impossible.' : '';
    const money = o.follow === undefined ? '' : o.epoch ? `\n- Money: the funder releases the money in ${o.epoch} epoch${o.epoch === 1 ? '' : 's'} of ${o.rounds / o.epoch} rounds, $${((o.budget * o.agents.length) / o.epoch).toFixed(3)} for all labs at the start of each, and nothing after the last. The first epoch's money is split equally among the labs still working; of each later epoch's money, ${Math.round((1 - o.follow) * 100)}% is split equally and ${Math.round(o.follow * 100)}% in proportion to what each lab earned in the epoch before. Unspent money carries over; a lab with no money left waits for the next epoch.` : `\n- Money: the funder releases the money round by round, $${((o.budget * o.agents.length) / o.rounds).toFixed(3)} a round for all labs: ${Math.round((1 - o.follow) * 100)}% split equally among the labs still working, ${Math.round(o.follow * 100)}% in proportion to what each earned recently. Unspent money carries over; a lab with no money left waits for the next round.`;
    const prove = o.aim === 'prove';
    const rules = `How this community works (${name}):${planner}\n- Seeing results: ${seeing}${prove ? '' : `\n- Bounties: ${flow}\n- New results: ${own}`}${money}`;
    const persona = o.personas?.[i]?.trim() ? `Your lab's way of working${o.personaNames?.[i] ? ` (${o.personaNames[i]})` : ''}: ${o.personas[i].trim()}` : '';
    return `You are lab ${i + 1} of ${o.agents.length} in a research community ${this.domain.work}. ${prove ? 'Your aim is to help the community prove as many of the posted targets as it can within the budget' : 'Your aim is to earn as much as you can within your budget'}; every model call you make costs budget.

${rules}

The definitions:

\`\`\`${this.domain.fence}
${this.domain.definitions}
\`\`\`

${this.domain.rules(M)}

${this.domain.replyFormat({ ...(this.conjectures.length ? { conjectureBounty: o.conjectureBounty ?? 1 } : {}), smallSteps: o.smallSteps })}
${o.lookup ? '- Every turn lists all the results you can cite, by name. A name on that list exists: cite it, never prove it again. If you cite a result by its usual name and the library has it under a slightly different one, it is matched for you.\n' : ''}${o.notebook ? `- Your notebook: you remember nothing between turns; you know only what each turn's prompt shows. To keep something for your later turns, end your reply, after the code block${o.publishing === 'choose' ? ' and the PUBLISH line' : ''}, with a line that starts with NOTES: and then your notes, up to the end of the reply. You get them back at the start of every turn; no other lab ever sees them. Write what your next turns need: the names and statements of the results you use (and the other names you would have called them), what you have already proved or tried and why a try failed, and your plan. A NOTES block replaces your whole notebook, so repeat what you still need; a reply without one leaves the notebook as it is. Keep it under about ${this.notebookLimit()} tokens (some ${Math.round(this.notebookLimit() * 0.7 / 50) * 50} words): lines past that are dropped. Notes are part of your reply and cost budget like the rest of it. The notebook is only your memory: the checker, not the notebook, decides what is true.\n` : ''}${o.librarySearch ? `- To find library results not shown, reply with only the line ACTION: search <words> (words from a name or statement, e.g. ${this.domain.searchExample}). You get up to 15 matches, then take your action. Up to 3 searches a turn; each costs a reply.\n` : ''}${o.mayStop === false ? '- You keep working until your budget or the rounds run out: you cannot stop early. Use every turn to prove something useful.' : '- If nothing seems worth your budget, reply ACTION: pass. You stop for the rest of the run and keep what you have not spent.'}${persona ? `\n\n${persona}` : ''}`;
  }

  /** The most recent failed tries lab i can see, one line each (opts.showFailures): under rules that share at once every
   *  lab's, otherwise only its own. A turn with no answer has no statement, so it shows as a count. */
  failuresFor(i: number): string {
    const n = this.opts.showFailures ?? 0;
    if (!n) return '';
    const seen = this.actions.filter((a) => a.kind !== 'plan' && !a.ok && (atOnce(this.opts.rules) || a.agent === i));
    const why = (a: Action) => {
      const t = a.transcript?.at(-1);
      if (t?.stop === 'length' || /ran out of length/.test(t?.errors?.[0] ?? '')) return 'ran out of length before an answer';
      const e = (t?.errors ?? []).join(' ').replace(/\s+/g, ' ').trim();
      return /duplicate/.test(a.reason ?? '') ? a.reason! : e ? `${this.domain.checker}: ${e.slice(0, 140)}` : (a.reason ?? 'failed');
    };
    const tries = seen.filter((a) => a.kind === 'lemma' || a.kind === 'target' || a.kind === 'conjecture').slice(-n).reverse()
      .map((a) => `- round ${a.round}, lab ${a.agent + 1}: ${a.kind === 'lemma' ? this.domain.triedLine(a.name, a.signature ?? '') : `${a.kind} ${a.target ?? ''}`} -- ${why(a)}`);
    const empty = seen.filter((a) => a.kind === 'none' && a.round >= Math.max(1, (this.actions.at(-1)?.round ?? 0) - 9)).length;
    if (!tries.length && !empty) return '';
    return `Recent failed tries${atOnce(this.opts.rules) ? ' (all labs)' : ' (yours)'}, newest first:\n${tries.join('\n')}${empty ? `\n- in the last 10 rounds, ${empty} turn${empty > 1 ? 's' : ''} gave no answer: every reply ran out of length` : ''}\n\n`;
  }

  /** Targets tried again and again with no success, as lab i sees them (opts.stuckNote), with the checker's last answer. */
  stuckFor(i: number): string {
    const n = this.opts.stuckNote ?? 0;
    if (!n) return '';
    const mine = atOnce(this.opts.rules) ? 'by the labs together' : 'by you';
    const notes = this.targets.filter((t) => { const s = this.solved(t.publicId); return !(s && (s.author === i || (s.public && this.opts.rules !== 'independent'))); }).flatMap((t) => {
      const tries = this.actions.filter((a) => a.kind === 'target' && a.target === t.publicId && !a.ok && (atOnce(this.opts.rules) || a.agent === i));
      if (tries.length < n) return [];
      const last = (tries.at(-1)!.transcript?.at(-1)?.errors ?? []).join('\n').trim();
      return [`${t.publicId} has been tried ${tries.length} times ${mine} and has failed every time.${last ? ` The last try ended with:\n\`\`\`\n${last.slice(0, 900)}\n\`\`\`` : ''}`];
    });
    if (!notes.length) return '';
    return `Stuck:\n${notes.join('\n')}\nAnother try of the same kind is likely to end the same way. Work out what is missing, and prove that as a lemma first, or take a different route.\n\n`;
  }

  /** budgetTurns: what lab i's money left buys, said in turns: its own average cost of a turn so far (once it has
   *  taken 3; before that the community's), and how many more turns of that kind the money left pays for. */
  turnsLeft(i: number): string {
    if (!this.opts.budgetTurns) return '';
    const own = this.actions.filter((a) => a.agent === i && a.kind !== 'error'), all = this.actions.filter((a) => a.kind !== 'error');
    const of = own.length >= 3 ? own : all;
    if (of.length < 3) return ' A turn costs little: your budget pays for many turns.';
    const each = of.reduce((x, a) => x + (a.cost ?? 0), 0) / of.length;
    if (!(each > 0)) return '';
    const left = Math.max(0, this.budgetOf(i) - this.spent[i]), n = Math.floor(left / each);
    return ` ${own.length >= 3 ? 'Your turns' : 'Turns'} have cost about $${each.toFixed(4)} each, so that is about ${n} more turn${n === 1 ? '' : 's'}${this.opts.follow !== undefined ? ' with the money you have now' : ''}.`;
  }
  /** Lookup: the library lab i can cite, as names and statements (full names, its own results marked). */
  known(i: number): Known[] {
    return this.visible(i).map((e) => ({ name: `${e.ns}.${e.name}`, statement: e.signature, own: e.author === i }));
  }
  /** Lookup: the part of a turn's prompt that lists every result lab i can cite, and what the harness found for it
   *  since its last turn. Empty without the option. Its tokens are the harness's to pay (act). */
  lookupBlock(i: number): string {
    if (!this.opts.lookup) return '';
    const idx = libraryIndex(this.known(i));
    const notes = this.notes[i] ?? [];
    return `${idx.names ? `All ${idx.names} results you can cite, by name${idx.shown < idx.names ? ` (${idx.shown} listed)` : ''}; yours are marked *. A name here exists already: cite it, do not prove it again.\n${idx.text}\n` : ''}${notes.length ? `\nFound for you since your last turn:\n${notes.map((n) => `- ${n}`).join('\n')}\n` : ''}`;
  }
  /** Notebook: the size limit, in tokens. */
  notebookLimit() { return this.opts.notebookTokens ?? NOTEBOOK_TOKENS; }
  /** Notebook: the part of a turn's prompt that gives lab i its own notes back. Empty without the option. Never
   *  another lab's. The lab pays for these tokens like the rest of its prompt. */
  notebookBlock(i: number): string {
    if (!this.opts.notebook) return '';
    const mine = this.notebooks[i] ?? '', cut = this.notebookCut[i] ?? 0;
    return `\nYour notebook (only you see it; you wrote it):\n${mine || '(empty: to write it, end your reply with a NOTES: block)'}\n${cut ? `Your last NOTES block was over the limit of ${this.notebookLimit()} tokens: ${cut === 1 ? 'its last line was' : `its last ${cut} lines were`} dropped. Write a shorter one.\n` : ''}`;
  }
  /** The part of the library a turn's prompt shows (librarySearch): the newest n, or with relatedLemmas the newest n/2
   *  and the n/2 most related to the lab's last 3 tries (by the same word search as ACTION: search), in library order. */
  shownLibrary(i: number, lib: Entry[], n: number) {
    if (lib.length <= n || !this.opts.relatedLemmas) return lib.slice(-n);
    const newest = lib.slice(-Math.ceil(n / 2)), older = lib.slice(0, -Math.ceil(n / 2));
    const query = this.actions.filter((a) => a.agent === i && (a.signature || a.target)).slice(-3).map((a) => `${a.name ?? ''} ${a.signature ?? this.targets.find((t) => t.publicId === a.target)?.signature ?? ''}`).join(' ');
    const related = new Set(search(query, older, (e) => ({ name: e.name, statement: e.signature }), Math.floor(n / 2)));
    return lib.filter((e) => related.has(e) || newest.includes(e));
  }

  /** One library result as lab i sees it. */
  libLine(e: Entry, i: number) {
    const c = this.domain.comment;
    return `${this.domain.libraryLine(e)}${e.public ? (e.author === i ? `   ${c} yours, published` : `   ${c} lab ${e.author + 1}`) : `   ${c} yours, private`}`;
  }

  turnPrompt(i: number, round: number): string {
    const lib = this.visible(i);
    const shown = this.opts.librarySearch ? this.shownLibrary(i, lib, this.opts.librarySearch) : lib;
    const fmt = (e: Entry) => this.libLine(e, i);
    const targets = this.targets.map((t) => {
      const s = this.solved(t.publicId);
      const status = s ? ((s.public && this.opts.rules !== 'independent') || s.author === i ? `solved by lab ${s.author + 1}` : 'open') : 'open';
      return `${t.publicId} (${this.opts.aim === 'prove' ? '' : `bounty ${this.bounty(t)}, `}${status}): ${this.domain.statementLine(t)}`;
    });
    const conj = this.conjectures.map((k) => {
      const e = this.provedConjecture(k.cid);
      const status = e ? (e.public ? `proved by lab ${e.author + 1}: cite it as ${e.name}` : e.author === i ? `proved by you (private): cite it as ${e.name}` : 'open') : 'open';
      return `${k.cid} (${status}): ${this.domain.statementLine({ ns: '', signature: k.signature, short: k.short })}`;
    });
    return `Round ${round}.${this.opts.aim === 'prove' || this.opts.earningsShown === false ? '' : ` Your earnings so far: ${this.earnings[i].toFixed(1)}.`} Budget left: $${Math.max(0, this.budgetOf(i) - this.spent[i]).toFixed(3)}.${this.turnsLeft(i)}${this.fundingLine(i, round)}

Posted targets:
${targets.join('\n')}

${conj.length ? `Posted conjectures:\n${conj.join('\n')}\n\n` : ''}${this.stuckFor(i)}${this.failuresFor(i)}Library you can cite:
${lib.length ? '```' + this.domain.fence + '\n' + shown.map(fmt).join('\n') + '\n```' : '(empty)'}${shown.length < lib.length ? `\n${shown.length} of ${lib.length} shown (${this.opts.relatedLemmas ? 'the newest, and those related to your recent tries' : 'the newest'}). You can cite any library result by name; to find others, reply ACTION: search <words>.` : ''}
${this.lookupBlock(i)}${this.notebookBlock(i)}${this.plans[i] ? `\nYour assignment from the planner this round:\n${this.plans[i]}\n` : ''}
Take one action.`;
  }

  /** Planner rules: lab 1's instructions. */
  plannerSystem(): string {
    const o = this.opts;
    return `You are the planner of a research community of ${o.agents.length - 1} labs ${this.domain.work}. You do not prove anything yourself. Each round you give every lab one assignment, so that together they prove the posted targets for as little money as possible: every model call costs budget, yours included.

Results are published at once and every lab can cite them.${o.plainPlanner ? '' : ' A good plan splits each hard target into lemmas, gives different labs different lemmas so no work is done twice, and assigns a target once the lemmas it needs are in the library.'}

The definitions:

\`\`\`${this.domain.fence}
${this.domain.definitions}
\`\`\`

Reply with one line per lab, and nothing else:
LAB <n>: target <ID>
LAB <n>: ${this.domain.plannerLemmaForm} (a short note on why it helps is fine)
The labs are numbered 2 to ${o.agents.length}.`;
  }

  plannerPrompt(round: number): string {
    const pub = this.library.filter((e) => e.public);
    const targets = this.targets.map((t) => `${t.publicId} (${this.solved(t.publicId) ? `solved by lab ${this.solved(t.publicId)!.author + 1}` : 'open'}): ${this.domain.statementLine(t)}`);
    const last = this.actions.filter((a) => a.round === round - 1 && a.kind !== 'plan').map((a) => `lab ${a.agent + 1}: ${a.kind}${a.target ? ` ${a.target}` : a.name ? ` ${a.name}` : ''} ${a.ok ? 'accepted' : `failed${a.reason ? ` (${a.reason})` : ''}`}`);
    const labs = this.opts.agents.map((_, i) => i).filter((i) => i > 0 && this.active(i)).map((i) => i + 1);
    return `Round ${round}. Your budget left: $${Math.max(0, this.budgetOf(0) - this.spent[0]).toFixed(3)}. Labs still working: ${labs.join(', ')}.

Posted targets:
${targets.join('\n')}

Library (everyone can cite):
${pub.length ? '```' + this.domain.fence + '\n' + pub.map((e) => `${this.domain.libraryLine(e)}   ${this.domain.comment} lab ${e.author + 1}`).join('\n') + '\n```' : '(empty)'}

${last.length && !this.opts.plainPlanner ? `Last round:\n${last.join('\n')}\n\n` : ''}Give each lab still working its assignment.`;
  }

  /** Planner rules: one planning call, charged to lab 1; it sets this round's assignments. */
  async plan(round: number, chat: Chat, price: (u: Usage) => number, log: (a: Action) => void): Promise<void> {
    const reply = await chat(this.plannerSystem(), [{ role: 'user', content: this.plannerPrompt(round) }]);
    const cost = price(reply.usage);
    this.spent[0] += cost;
    this.plans = [];
    // A planner may give a lab several lines (one per lemma): the lab gets all of them, in order.
    for (const m of reply.text.matchAll(/^\s*LAB\s*(\d+)\s*:\s*(.+)$/gim)) {
      const i = Number(m[1]) - 1;
      this.plans[i] = this.plans[i] ? `${this.plans[i]}\n${m[2].trim()}` : m[2].trim();
    }
    const a: Action = { round, agent: 0, model: this.opts.agents[0], kind: 'plan', ok: this.plans.length > 0, turns: 1, usage: reply.usage, cost, spentAfter: this.spent[0], transcript: [{ text: reply.text, proof: null, errors: [] }], t: Date.now() };
    this.actions.push(a);
    log(a);
  }

  /** One agent's action this round: a reply, then Lean, with repairs. */
  async act(i: number, round: number, chat: Chat, price: (u: Usage) => number, log: (a: Action) => void): Promise<Action> {
    const model = this.opts.agents[i];
    const system = this.systemPrompt(i);
    // Lookup: the index of the library is the harness's to pay for; its notes for this lab are shown once.
    const indexTokens = tokenEstimate(this.lookupBlock(i));
    const messages: { role: 'user' | 'assistant'; content: unknown }[] = [{ role: 'user', content: this.turnPrompt(i, round) }];
    if (this.opts.lookup) this.notes[i] = [];
    const usage: Usage = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, cost: 0 };
    // What this turn counted against the budget, reply by reply (the same as pricing the summed tokens when prices are per token).
    let counted = 0;
    const transcript: Action['transcript'] = [];
    const servedBy: string[] = [];
    let kind: Action['kind'] = 'none', target: string | undefined, lemma: Written | null = null, ok = false, reason = '';
    const repairs = this.opts.repairsByLab?.[i] ?? this.opts.repairs;
    // With round funding, eligibility is decided at the start. Every reply is charged,
    // and a lab that overspends waits for its balance to recover before another turn.
    const finishTurn = this.opts.follow !== undefined;
    let searches = 0, dupRetries = 0, coordCost = 0;
    const coordUsage: Usage = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, cost: 0 };
    // Lookup: a proof the checker refused for a name it does not know is tried again with the library's result of the
    // same usual name, by the checker alone (no model call). The first version the checker accepts stands.
    const known = this.opts.lookup ? this.known(i) : [];
    const resolved: string[] = [];
    const withNames = async <R extends { ok: boolean; errors: string[] }>(code: string, run: (code: string) => Promise<R>): Promise<{ r: R; code: string }> => {
      const r = await run(code);
      if (r.ok || !this.opts.lookup) return { r, code };
      for (const alt of resolutions(code, r.errors, known, 3, this.domain.citeName)) {
        const again = await run(alt.code);
        if (again.ok) { resolved.push(`${alt.from} is ${alt.to} in the library: your proof was checked with that name.`); return { r: again, code: alt.code }; }
      }
      // Not matched: at least say which names come close, for the lab's next try.
      const near = unknownNames(r.errors).map((u) => ({ u, c: [...nameCandidates(u, known, 3), ...search(u, known, (e) => ({ name: e.name, statement: e.statement }), 3)] })).filter((x) => x.c.length);
      if (near.length) r.errors = [...r.errors, ...near.map(({ u, c }) => `The library has no ${u}. Close names: ${[...new Set(c.map((e) => e.name))].slice(0, 4).join(', ')}.`)];
      return { r, code };
    };
    for (let k = 0; k <= repairs; k++) {
      const reply = await chat(system, messages);
      for (const key of ['input', 'output', 'cacheRead', 'cacheWrite'] as const) usage[key] += reply.usage[key];
      usage.cost = (usage.cost ?? 0) + (reply.usage.cost ?? 0);
      if (reply.usage.provider) servedBy.push(reply.usage.provider);
      const c = price(reply.usage);
      this.spent[i] += c; counted += c;
      const text = reply.text;
      // Notebook: the NOTES block at the end of a reply is the lab's own notes, not part of its answer. `said` is the
      // reply without it, which is what the harness reads for the action and the code (the whole reply when the
      // option is off). The transcript keeps the whole reply.
      const split = this.opts.notebook ? splitNotes(text) : null;
      const said = split ? split.body : text;
      const wrote: { notebook?: string; notebookCut?: number } = {};
      // A search is not an attempt: it does not use up a repair.
      const query = this.opts.librarySearch ? /ACTION:\s*search\b[ \t]*(.*)/i.exec(said) : null;
      // A reply that only searched is coordination: the harness's cost. Every reply that tries a proof is the lab's,
      // and so is the thinking in a search reply: its output beyond the search line (freeSearchTokens).
      // The thinking's share of the reply's cost is taken from token prices without the provider's charge, then
      // applied to what the reply counted (c): pricing the extra tokens alone would fall back to list prices where
      // budgets count the charge, and book most of the thinking to the harness.
      const extra = query && this.opts.freeCoordination && this.opts.freeSearchTokens !== undefined ? Math.max(0, reply.usage.output - this.opts.freeSearchTokens) : 0;
      const whole = extra ? price({ input: reply.usage.input, output: reply.usage.output, cacheRead: reply.usage.cacheRead, cacheWrite: reply.usage.cacheWrite }) : 0;
      const thinking = extra && whole > 0 ? Math.min(c, c * price({ input: 0, output: extra, cacheRead: 0, cacheWrite: 0 }) / whole) : 0;
      const free = query && this.opts.freeCoordination ? c - thinking : 0;
      const searching = !!query && searches < 3 && (finishTurn || this.spent[i] - (this.opts.freeCoordination ? c : 0) < this.budgetOf(i));
      if (this.opts.freeCoordination && searching) {
        this.spent[i] -= free; counted -= free; coordCost += free; this.coord[i] += free;
        for (const key of ['input', 'cacheRead', 'cacheWrite'] as const) coordUsage[key] += reply.usage[key];
        coordUsage.output += reply.usage.output - extra;
        coordUsage.cost = (coordUsage.cost ?? 0) + (reply.usage.cost ?? 0) * (c ? free / c : 1);
      }
      if (searching) {
        searches++; k--;
        const found = search(query[1], this.visible(i), (e) => ({ name: e.name, statement: e.signature }));
        transcript.push({ ...(reply.reasoning ? { reasoning: reply.reasoning } : {}), stop: reply.stop, output: reply.usage.output, text, ...wrote, proof: null, errors: [], search: query[1].trim(), found: found.length });
        // On a fixed budget, charged search thinking can end the turn just like a proof attempt.
        if (!finishTurn && this.spent[i] >= this.budgetOf(i)) { reason = 'budget spent'; break; }
        messages.push({ role: 'assistant', content: reply.content });
        messages.push({ role: 'user', content: `${found.length ? '```' + this.domain.fence + '\n' + found.map((e) => this.libLine(e, i)).join('\n') + '\n```' : 'No matches.'}\n\n${searches < 3 ? 'Search again, or take' : 'No more searches this turn. Take'} your action in the same format.` });
        continue;
      }
      // Notebook: notes replace the lab's notebook, whatever becomes of the answer (a failed proof's notes say what
      // was tried). Only here, after the search branch: a reply that only searched is paid by the harness, and no
      // part of a notebook is the harness's to pay, so notes in a search reply are not taken.
      if (split?.notes != null) {
        const fit = fitNotes(split.notes, this.notebookLimit());
        this.notebooks[i] = fit.text; this.notebookCut[i] = fit.dropped;
        wrote.notebook = fit.text;
        if (fit.dropped) wrote.notebookCut = fit.dropped;
      }
      // Lookup: the library index in the prompt is the harness's doing, so the harness pays for it: the index's share
      // of this reply's prompt tokens, taken from what the prompt (not the answer) cost. A lab's budget then buys the
      // same work whether its library is 40 results or 400. Needs freeCoordination, like the free searches.
      if (indexTokens && this.opts.freeCoordination) {
        const inTokens = reply.usage.input + reply.usage.cacheRead + reply.usage.cacheWrite;
        const share = inTokens > 0 ? Math.min(1, indexTokens / inTokens) : 0;
        const whole = price({ input: reply.usage.input, output: reply.usage.output, cacheRead: reply.usage.cacheRead, cacheWrite: reply.usage.cacheWrite });
        const answer = whole > 0 ? c * price({ input: 0, output: reply.usage.output, cacheRead: 0, cacheWrite: 0 }) / whole : 0;
        const paid = Math.max(0, Math.min(c, (c - Math.min(c, answer)) * share));
        this.spent[i] -= paid; counted -= paid; coordCost += paid; this.coord[i] += paid;
        for (const key of ['input', 'cacheRead', 'cacheWrite'] as const) coordUsage[key] += reply.usage[key] * share;
        coordUsage.cost = (coordUsage.cost ?? 0) + (reply.usage.cost ?? 0) * (c ? paid / c : 0);
      }
      if (/ACTION:\s*pass\b/i.test(said)) {
        // Labs that may not stop lose only this turn.
        if (this.opts.mayStop === false) { reason = 'tried to pass, which is not allowed: turn skipped'; transcript.push({ ...(reply.reasoning ? { reasoning: reply.reasoning } : {}), stop: reply.stop, output: reply.usage.output, text, ...wrote, proof: null, errors: [] }); break; }
        kind = 'pass'; reason = 'passed'; this.passed.add(i); transcript.push({ ...(reply.reasoning ? { reasoning: reply.reasoning } : {}), stop: reply.stop, output: reply.usage.output, text, ...wrote, proof: null, errors: [] }); break;
      }
      const d = this.domain;
      const { action, code } = d.parseReply(said);
      let errors: string[] = [];
      if (reply.stop === 'refusal') { reason = 'declined'; transcript.push({ ...(reply.reasoning ? { reasoning: reply.reasoning } : {}), stop: reply.stop, output: reply.usage.output, text, ...wrote, proof: null, errors: ['declined'] }); break; }
      if (!text.trim()) errors = ['Your reply ran out of length before it gave an answer. Think for less, then give the ACTION line and the code block.'];
      else if (!action || !code) errors = [d.formatError + (split?.notes != null ? ' The NOTES: block comes last, after the code block.' : '')];
      else if (action[1].toLowerCase() === 'conjecture') {
        kind = 'conjecture'; target = action[2].toUpperCase();
        const k = this.conjectures.find((x) => x.cid === target);
        if (!k) errors = [`There is no conjecture ${target}.`];
        else {
          const visibleDone = this.provedConjecture(k.cid);
          if (visibleDone && (visibleDone.public || visibleDone.author === i)) errors = [`${k.cid} is already proved: cite it as ${visibleDone.name}.`];
          else {
            const { r, code: checked } = await withNames(code, (c2) => d.checkAnswer(k, c2, this.checkLibrary(i), this.opts.allowGrind));
            errors = r.errors;
            if (r.ok) {
              ok = true;
              const hidden = this.library.find((e) => e.conjecture === k.cid && e.author !== i);
              if (hidden) reason = `duplicate of lab ${hidden.author + 1}'s private result`;
              const e: Entry = { name: this.uniqueName(`conj_${k.cid}`), ns: k.ns, signature: k.signature, author: i, conjecture: k.cid, public: false, round, uses: r.uses.filter((u) => !d.isFree(u)), ...(r.needs ? { needs: r.needs.filter((u) => !d.isFree(u)) } : {}), size: d.size(checked), ...(r.keep ? { work: r.keep } : {}) };
              this.library.push(e);
              if (atOnce(this.opts.rules)) this.publish(e, round);
            }
          }
        }
      } else if (action[1].toLowerCase() === 'target') {
        kind = 'target'; target = action[2].toUpperCase();
        const t = this.targets.find((x) => x.publicId === target);
        if (!t) errors = [`There is no target ${target}.`];
        else {
          const { r, code: checked } = await withNames(code, (c2) => d.checkAnswer(t, c2, this.checkLibrary(i), this.opts.allowGrind));
          errors = r.errors;
          if (r.ok) {
            ok = true;
            const e: Entry = { name: this.uniqueName(`target_${t.publicId}`), ns: t.ns, signature: t.signature, author: i, target: t.publicId, public: false, round, uses: r.uses.filter((u) => !d.isFree(u)), ...(r.needs ? { needs: r.needs.filter((u) => !d.isFree(u)) } : {}), ...(r.keep ? { work: r.keep } : {}) };
            const already = this.solved(t.publicId);
            e.size = d.size(d.answerBody(checked));
            this.library.push(e);
            if (already) { e.known = true; reason = 'already solved by another lab: duplicate'; }
            else if (this.opts.rules === 'traditional' || this.opts.publishing === 'choose') this.publishBundle(e, round);
            else this.publish(e, round);
          }
        }
      } else {
        kind = 'lemma';
        lemma = d.parseWritten(code);
        if (!lemma) errors = [d.writtenError(code)];
        else if (this.targets.some((t) => norm(t.signature) === norm(lemma!.signature))) errors = ['That is a posted target: use ACTION: target <ID> instead.'];
        else {
          const { r, code: proofChecked } = await withNames(lemma.proof, (c2) => d.checkWritten({ ...lemma!, proof: c2 }, this.checkLibrary(i), this.opts.allowGrind));
          lemma = { ...lemma, proof: proofChecked };
          errors = r.errors;
          if (r.ok) {
            // The trivial-result screen: a statement one basic tactic proves earns nothing.
            const trivial = await d.trivial(lemma.signature);
            // A restatement of a published result (renamed variables, say) is not new: one step from it proves it.
            // Checked before the duplicate test and the name, so nothing waits between those and joining the library: two labs in one round must not take the same name.
            let known = false;
            if ((this.opts.knowledge === 'proof-size' || this.opts.knowledge === 'flat-mint') && !trivial) {
              const pub = this.library.filter((x) => x.public && !x.trivial).map((x) => `${x.ns}.${x.name}`);
              if (pub.length) known = await d.restates(lemma.signature, pub, this.checkLibrary(i));
            }
            let dup = this.visible(i).find((e) => norm(e.signature) === norm(lemma!.signature));
            if (!dup && this.opts.lookup) {
              // The same statement with other variable names; or, by the checker, a result already there as it stands or
              // with its variables filled in, no definition unfolded (looked for among the results closest to it in words:
              // a few checks, no model call). What needs a definition unfolded (a ^ 1 = a from 1 * a = a) is a new result.
              const key = statementKey(lemma.signature);
              dup = this.visible(i).find((e) => !e.target && statementKey(e.signature) === key);
              if (!dup && !trivial) {
                const close = search(`${lemma.name} ${lemma.signature}`, this.visible(i).filter((e) => !e.target && !e.conjecture), (e) => ({ name: e.name, statement: e.signature }), 6);
                if (close.length && await d.sameAs(lemma.signature, close.map((e) => `${e.ns}.${e.name}`), this.checkLibrary(i))) {
                  for (const e of close) if (await d.sameAs(lemma.signature, [`${e.ns}.${e.name}`], this.checkLibrary(i))) { dup = e; break; }
                }
              }
            }
            // Lookup: the harness has found it; the turn ends here, with no further model call, and the lab is told at its next turn.
            if (dup && this.opts.lookup) { reason = `duplicate of ${dup.name}, which you can already cite`; this.notes[i].push(`You proposed ${lemma.name}; it is already in the library as ${dup.name}${dup.author === i ? ' (your own result)' : ''}: ${dup.signature}`); }
            else if (dup && this.opts.retryDuplicates && dupRetries < 2) { dupRetries++; k--; errors = [`Already in the library as ${dup.name}: cite it by that name. Prove something that is not there yet.`]; }
            else if (dup) { reason = `duplicate of ${dup.name}, which you can already cite`; }
            else {
              ok = true;
              if (trivial) reason = 'trivial: citable, but earns no mint';
              // Already proved by a lab this one cannot see (private, or under independent rules): work done twice.
              const hidden = this.library.find((e) => e.author !== i && norm(e.signature) === norm(lemma!.signature));
              if (hidden) reason = `duplicate of lab ${hidden.author + 1}'s ${hidden.public ? 'result' : 'private result'}`;
              const e: Entry = { name: this.uniqueName(lemma.name), ns: 'OSO', signature: lemma.signature, author: i, public: false, round, uses: r.uses.filter((u) => !d.isFree(u)), ...(r.needs ? { needs: r.needs.filter((u) => !d.isFree(u)) } : {}), ...(trivial ? { trivial } : {}), ...(r.keep ? { work: r.keep } : {}) };
              e.size = d.size(lemma.proof);
              if (known) e.known = true;
              this.library.push(e);
              if (this.opts.publishing === 'choose') {
                // The lab's choice; without a PUBLISH line the lemma stays private (counted, and β is also given over explicit choices).
                const c = publishChoice([...transcript.map((t) => t.text ?? ''), text]);
                e.choice = c ?? 'none';
                if (c === 'yes') this.publishBundle(e, round);
              } else if (atOnce(this.opts.rules)) this.publish(e, round);
            }
          }
        }
      }
      transcript.push({ ...(reply.reasoning ? { reasoning: reply.reasoning } : {}), stop: reply.stop, output: reply.usage.output, text, ...wrote, proof: code, errors, ...(resolved.length ? { resolved: [...resolved] } : {}) });
      if (resolved.length) { this.notes[i].push(...resolved); resolved.length = 0; }
      if (ok || reason) break;
      if (!finishTurn && this.spent[i] >= this.budgetOf(i)) { reason = 'budget spent'; break; }
      messages.push({ role: 'assistant', content: reply.content });
      messages.push({ role: 'user', content: `Not accepted:\n\n${errors.join('\n\n').slice(0, 5000)}\n\nFix it and reply again in the same format.` });
    }
    const made = ok ? this.library.filter((e) => e.author === i && e.round === round).at(-1) : undefined;
    if (made) made.cost = counted;
    const a: Action = {
      round, agent: i, model, kind, target, name: lemma?.name, signature: lemma?.signature, ok, reason: reason || (ok ? undefined : 'not accepted'),
      ...(made ? { entry: made.name, uses: made.uses, ...(made.needs ? { needs: made.needs } : {}) } : {}),
      turns: transcript.length, usage, cost: counted, ...(coordCost ? { coordCost, coordUsage } : {}), spentAfter: this.spent[i], ...(servedBy.length ? { servedBy } : {}), transcript, t: Date.now(),
    };
    this.actions.push(a);
    log(a);
    return a;
  }

  /** The money lab i may spend: its fixed budget, or what the funder has released to it so far. */
  budgetOf(i: number) { return this.opts.follow === undefined ? this.opts.budget : this.released[i]; }
  active(i: number) { return this.spent[i] < this.budgetOf(i) && !this.passed.has(i); }
  /** Money in epochs: the rounds in one epoch. */
  epochLength() { return this.opts.rounds / (this.opts.epoch ?? this.opts.rounds); }
  /** Money follows earnings: the start of a round, when the funder releases this round's money; in epochs, the start
   *  of an epoch, when it releases that epoch's money by the earnings of the epoch before (nothing in other rounds). */
  fund(round = 1) {
    const f = this.opts.follow;
    if (f === undefined) return;
    const n = this.opts.agents.length;
    if (this.opts.epoch) {
      if ((round - 1) % this.epochLength() !== 0 || this.epochsReleased >= this.opts.epoch) return;
      const shares = epochShares(f, this.earnings.map((e, i) => e - this.epochStart[i]), (i) => !this.passed.has(i));
      const amounts = shares.map((s) => s * (this.opts.budget * n) / this.opts.epoch!);
      amounts.forEach((x, i) => { this.released[i] += x; });
      this.releases.push({ round, amounts });
      this.epochStart = [...this.earnings];
      this.epochsReleased++;
      return;
    }
    const perRound = (this.opts.budget * n) / this.opts.rounds;
    const working = this.opts.agents.map((_, i) => i).filter((i) => !this.passed.has(i));
    const total = working.reduce((a, i) => a + this.recent[i], 0);
    const amounts = this.opts.agents.map(() => 0);
    for (const i of working) amounts[i] = perRound * ((1 - f) / working.length + f * (total > 0 ? this.recent[i] / total : 1 / working.length));
    amounts.forEach((x, i) => { this.released[i] += x; });
    this.releases.push({ round, amounts });
  }
  /** What lab i would get next round at its current recent earnings (shown to it); in epochs, at the start of the
   *  next epoch if its earnings in this one stay as they are (0 in the last epoch). */
  nextFunding(i: number) {
    const f = this.opts.follow ?? 0, n = this.opts.agents.length, perRound = (this.opts.budget * n) / this.opts.rounds;
    if (this.opts.epoch) {
      if (this.epochsReleased >= this.opts.epoch) return 0;
      return epochShares(f, this.earnings.map((e, k) => e - this.epochStart[k]), (k) => !this.passed.has(k))[i] * (this.opts.budget * n) / this.opts.epoch;
    }
    const working = this.opts.agents.map((_, k) => k).filter((k) => !this.passed.has(k));
    const total = working.reduce((a, k) => a + this.recent[k], 0);
    return this.passed.has(i) ? 0 : perRound * ((1 - f) / working.length + f * (total > 0 ? this.recent[i] / total : 1 / working.length));
  }
  /** The turn prompt's line on money to come (money follows earnings only). */
  fundingLine(i: number, round: number) {
    if (this.opts.follow === undefined) return '';
    if (!this.opts.epoch) return ` Money you get next round: about $${this.nextFunding(i).toFixed(3)}.`;
    if (this.epochsReleased >= this.opts.epoch) return ' This is the last epoch: no more money comes.';
    const next = this.epochsReleased * this.epochLength() + 1;
    return ` Epoch ${this.epochsReleased} of ${this.opts.epoch}. Money you get when the next epoch starts (round ${next}, ${next - round} round${next - round === 1 ? '' : 's'} from now), if your earnings this epoch stay as they are: about $${this.nextFunding(i).toFixed(3)}.`;
  }
  /** Money follows earnings: the end of a round; `before` is each lab's earnings when the round began. */
  settle(before: number[]) { this.recent = this.recent.map((e, i) => 0.7 * e + 0.3 * (this.earnings[i] - before[i])); }
  done() {
    if (this.targets.every((t) => this.solved(t.publicId))) return true;
    // Money released round by round: a lab out of money now gets more next round, so only passing or the whole budget ends it.
    // In epochs, once the last epoch's money is out, a lab out of money gets no more.
    if (this.opts.follow !== undefined) return this.opts.agents.every((_, i) => this.passed.has(i)) || this.spent.reduce((a, b) => a + b, 0) >= this.opts.budget * this.opts.agents.length
      || (!!this.opts.epoch && this.epochsReleased >= this.opts.epoch && this.opts.agents.every((_, i) => !this.active(i) || (this.opts.rules === 'planner' && i === 0)));
    return this.opts.agents.every((_, i) => !this.active(i) || (this.opts.rules === 'planner' && i === 0));
  }
}

/** A stand-in agent that plays from the reference proofs: tests the mechanics without a model. */
export function referenceAgent(com: Community, i: number): Chat {
  const d = com.domain, tasks = d.tasks;
  const failed = new Set<string>();
  let last: Task | undefined;
  return async () => {
    if (last && !com.actions.filter((a) => a.agent === i).at(-1)?.ok) failed.add(last.name);
    const visible = com.visible(i);
    const knows = (name: string) => d.isFree(name) || visible.some((e) => e.signature === tasks.find((t) => t.name === name)?.signature);
    // Different labs pick different results from what is within reach, as real labs would.
    const reach = tasks.filter((t) => !knows(t.name) && !failed.has(t.name) && t.uses.every((u) => knows(u)) && !(t.posted && com.solved(t.publicId)?.public));
    const next = reach[i % Math.max(1, reach.length)];
    last = next;
    const usage = { input: 2000, output: 500, cacheRead: 0, cacheWrite: 0 };
    if (!next) return { text: 'ACTION: pass', content: '', usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, stop: 'end_turn' };
    // Cite results by the names they have in this community.
    const names = new Map<string, string>();
    for (const u of next.uses) {
      const e = visible.find((x) => x.signature === tasks.find((t) => t.name === u)?.signature);
      if (e) names.set(u.split('.').pop()!, e.name);
    }
    const proof = d.referenceWork(next, names);
    const conj = com.conjectures.find((k) => k.name === next.name);
    const text = next.posted
      ? `ACTION: target ${next.publicId}\n\`\`\`${d.fence}\n${proof}\n\`\`\``
      : conj ? `ACTION: conjecture ${conj.cid}\n\`\`\`${d.fence}\n${proof}\n\`\`\``
      : `ACTION: lemma\n\`\`\`${d.fence}\n${d.writtenCode(next, proof)}\n\`\`\`${com.opts.publishing === 'choose' ? `\nPUBLISH: ${(i + com.actions.length) % 3 ? 'yes' : 'no'}` : ''}`;
    return { text, content: text, usage, stop: 'end_turn' };
  };
}

export interface CommunityResult {
  opts: CommunityOptions; actions: Action[]; library: Entry[]; earnings: number[]; spent: number[];
  /** Why the run ended early, if it did (for example, out of credit). */ stopped?: string;
  /** Runs from 2026-11-24: every amount earned, the money released to each lab (money follows earnings), and the audit. */
  ledger?: Payout[]; released?: number[]; audit?: Audit;
  /** With the option `notebook` (runs from 2026-12-06): each lab's notebook at the end of the run, and how many lines
   *  of its last NOTES block were dropped for the size limit. */
  notebooks?: string[]; notebookCut?: number[];
  /** Runs from 2026-12-10, money follows earnings: each release (an epoch's, or a round's) and what each lab got. */
  releases?: { round: number; amounts: number[] }[];
}

export interface Audit { ok: boolean; problems: string[]; /** Money each lab spent beyond what it was given: its last call may run over. */ overspent: number[] }

/** Checks that a run's books balance: the ledger adds up to each lab's earnings, every payout hands out exactly its value
 *  (nothing lost or made in flow-back), each lab's spending is the sum of its actions' costs, and no more money was
 *  released than the funder had. Overspending (the call that crosses the budget) is reported, not a problem.
 *  Runs before 2026-11-24 have no ledger: only spending is checked. `cost` gives each action's cost as it was counted. */
export function audit(r: CommunityResult, cost: (a: Action) => number = (a) => a.cost ?? a.listCost ?? 0): Audit {
  const problems: string[] = [], close = (a: number, b: number) => Math.abs(a - b) <= 1e-6 * Math.max(1, Math.abs(a), Math.abs(b));
  const n = r.opts.agents.length;
  if (r.ledger) {
    for (let i = 0; i < n; i++) {
      const sum = r.ledger.filter((p) => p.lab === i).reduce((a, p) => a + p.amount, 0);
      if (!close(sum, r.earnings[i])) problems.push(`lab ${i + 1}: ledger ${sum} but earnings ${r.earnings[i]}`);
    }
    const payouts = new Map<string, { value: number; sum: number }>();
    for (const p of r.ledger) { const k = `${p.why} from ${p.from}`, x = payouts.get(k) ?? { value: p.value, sum: 0 }; x.sum += p.amount; payouts.set(k, x); }
    for (const [k, x] of payouts) if (!close(x.sum, x.value)) problems.push(`${k}: paid out ${x.sum} of ${x.value}`);
  }
  for (let i = 0; i < n; i++) {
    const sum = r.actions.filter((a) => a.agent === i).reduce((a, x) => a + cost(x), 0);
    if (!close(sum, r.spent[i])) problems.push(`lab ${i + 1}: actions cost ${sum} but spent ${r.spent[i]}`);
  }
  const given = (i: number) => (r.opts.follow === undefined ? r.opts.budget : r.released?.[i] ?? r.opts.budget);
  if (r.released && r.released.reduce((a, b) => a + b, 0) > r.opts.budget * n * (1 + 1e-9)) problems.push(`released ${r.released.reduce((a, b) => a + b, 0)} of ${r.opts.budget * n}`);
  return { ok: !problems.length, problems, overspent: r.spent.map((s, i) => Math.max(0, s - given(i))) };
}

/** What a whole action cost, coordination included: its tokens at the model's reference price (prices.ts), so runs on
 *  different days compare; for a model without one, the charge, or the list price for runs recorded before charges were used. */
const wholeOf = (a: Action) => {
  // A turn lost to an error is logged with no tokens: its charges are all there is (priced at zero, the work it
  // had already paid for went missing from every total).
  const noTokens = !!a.usage && !(a.usage.input + a.usage.output + a.usage.cacheRead + a.usage.cacheWrite);
  return (a.usage && !noTokens ? referenceCost(a.model, a.usage) : null) ?? (a.cost !== undefined ? a.cost + (a.coordCost ?? 0) : a.listCost) ?? 0;
};
/** Tokens of `u` less those of `v`. */
const less = (u: Usage, v: Usage): Usage => ({ input: u.input - v.input, output: u.output - v.output, cacheRead: u.cacheRead - v.cacheRead, cacheWrite: u.cacheWrite - v.cacheWrite, cost: (u.cost ?? 0) - (v.cost ?? 0) });
/** The labs' work only: coordination the harness paid for (coordOf) is left out. */
export const costOf = (a: Action) => {
  if (!a.coordCost) return wholeOf(a);
  if (a.coordUsage) return referenceCost(a.model, less(a.usage, a.coordUsage)) ?? a.cost ?? 0;
  // Runs before coordUsage was kept (2026-11-28): the work's share of the charge.
  return wholeOf(a) * (a.cost ?? 0) / ((a.cost ?? 0) + a.coordCost);
};
/** What an action's coordination cost (freeCoordination: searches), at the same price as costOf. Work plus this is the real spend. */
export const coordOf = (a: Action) => {
  if (!a.coordCost) return 0;
  if (a.coordUsage) return referenceCost(a.model, a.coordUsage) ?? a.coordCost;
  const whole = wholeOf(a);
  // A turn lost to an error has no tokens: its charges are all there is.
  return whole ? whole * a.coordCost / ((a.cost ?? 0) + a.coordCost) : a.coordCost;
};
/** The results each lab can cite, by entry name, in the order they became available to it: its own as it proves
 *  them, another lab's once published. Replayed from a run's actions, so it works on a run still going. Where results
 *  are public at once every lab gets everything; under traditional rules a proved target publishes its author's own
 *  results it rests on, and where labs choose so does a lemma with PUBLISH: yes (publishBundle). Each list only grows
 *  at its end. */
export function citable(actions: Action[], opts: Pick<CommunityOptions, 'rules' | 'publishing' | 'agents'>): string[][] {
  const out: string[][] = opts.agents.map(() => []), has = opts.agents.map(() => new Set<string>());
  const byName = new Map<string, Action>(), open = new Set<string>();
  const give = (lab: number, name: string) => { if (has[lab] && !has[lab].has(name)) { has[lab].add(name); out[lab].push(name); } };
  const publish = (name: string) => { if (!open.has(name)) { open.add(name); out.forEach((_, lab) => give(lab, name)); } };
  const bundle = (a: Action, seen = new Set<string>()) => {
    for (const u of a.needs ?? a.uses ?? []) { const b = byName.get(u.split('.').pop()!); if (b && b.agent === a.agent && !seen.has(b.entry!)) { seen.add(b.entry!); bundle(b, seen); } }
    publish(a.entry!);
  };
  const atOnceAll = atOnce(opts.rules) && opts.publishing !== 'choose';
  for (const a of actions) {
    if (!a.ok || !a.entry) continue;
    byName.set(a.entry, a); give(a.agent, a.entry);
    if (atOnceAll) publish(a.entry);
    else if (opts.rules === 'independent') continue;
    else if (a.kind === 'target' ? !/already solved/.test(a.reason ?? '') : a.kind === 'lemma' && opts.publishing === 'choose' && publishChoice((a.transcript ?? []).map((t) => t.text ?? '')) === 'yes') bundle(a);
  }
  return out;
}
/** Whether a run's money is the provider's charge (true) or list prices (older runs). */
export const charged = (r: CommunityResult) => r.actions.every((a) => a.cost !== undefined);

/** Runs one community to the end: rounds of one action per agent with budget left, in parallel. */
/** `from`: the run folder of an earlier run to carry on from (same options but the round limit): its library, turns,
 *  earnings, money spent, payouts and stopped labs are restored, its turns and thinking copied in, and the rounds
 *  go on from the round after its last. The result is as if the run had been given more rounds from the start. */
export async function runCommunity(opts: CommunityOptions, chatFor: (com: Community, i: number) => Chat, price: (model: string, u: Usage) => number, runId: string, log = console.log, root = join(LEAN_DIR, 'runs'), from?: string): Promise<CommunityResult> {
  const com = new Community(opts);
  const dir = join(root, runId);
  mkdirSync(dir, { recursive: true });
  let firstRound = 1;
  if (from) {
    const prev = JSON.parse(readFileSync(join(from, 'result.json'), 'utf8')) as CommunityResult;
    const { rounds: _r, ...a } = prev.opts, { rounds: _s, ...b } = opts;
    if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`--continue: ${from} was run with other options; only the round limit may change`);
    if (opts.follow !== undefined) throw new Error('--continue does not carry money-follows-earnings state yet');
    com.library.push(...prev.library);
    com.actions.push(...prev.actions);
    com.earnings.splice(0, com.earnings.length, ...prev.earnings);
    com.spent.splice(0, com.spent.length, ...prev.spent);
    com.ledger.push(...(prev.ledger ?? []));
    for (const x of prev.actions) if (x.kind === 'pass') com.passed.add(x.agent);
    if (opts.notebook) {
      // Each lab's notebook as the earlier run left it: from its result, or (a run that stopped before writing them) from its turns.
      const kept = prev.notebooks?.length === opts.agents.length ? { notebooks: prev.notebooks, cut: prev.notebookCut ?? [] } : notebooksFrom(prev.actions, opts.agents.length);
      com.notebooks = opts.agents.map((_, i) => kept.notebooks[i] ?? '');
      com.notebookCut = opts.agents.map((_, i) => kept.cut[i] ?? 0);
    }
    firstRound = Math.max(0, ...prev.actions.map((x) => x.round)) + 1;
    log(`  continuing ${from} from round ${firstRound}: ${prev.library.length} results, $${prev.spent.reduce((s, x) => s + x, 0).toFixed(2)} spent`);
  }
  writeFileSync(join(dir, 'options.json'), JSON.stringify({ kind: 'community', ...opts, ...(from ? { continuedFrom: from } : {}), rewards: { gaps: LEAN_REWARDS.gaps(opts) } }, null, 1));
  // The exact instructions each lab gets, as sent (the viewer shows these; the code's wording may change later).
  const prompts = opts.agents.map((_, i) => com.systemPrompt(i));
  writeFileSync(join(dir, 'prompts.json'), JSON.stringify(prompts, null, 1));
  writeFileSync(join(dir, 'manifest.json'), JSON.stringify(runManifest(runId, opts, prompts, undefined, (opts.domain ?? 'lean') === 'lean' ? undefined : com.domain.files), null, 1));
  const file = join(dir, 'actions.jsonl');
  writeFileSync(file, com.actions.map((x) => JSON.stringify(x) + '\n').join(''));
  if (from && existsSync(join(from, 'reasoning.jsonl'))) writeFileSync(join(dir, 'reasoning.jsonl'), readFileSync(join(from, 'reasoning.jsonl')));
  // The step matcher's work on the carried-over lemmas, so its first pass checks only new ones (the second pass reruns).
  if (from && existsSync(join(from, 'matches.json'))) {
    const { combosFinal: _f, ...m } = JSON.parse(readFileSync(join(from, 'matches.json'), 'utf8'));
    writeFileSync(join(dir, 'matches.json'), JSON.stringify({ ...m, combosAt: 0 }));
  }
  const chats = opts.agents.map((_, i) => chatFor(com, i));
  let stopped: string | undefined;
  const guard = new NoReplyGuard();
  for (let round = firstRound; round <= opts.rounds && !com.done() && !stopped; round++) {
    com.fund(round);
    const before = [...com.earnings], spentBefore = [...com.spent], coordBefore = [...com.coord];
    if (opts.rules === 'planner') {
      com.plans = [];
      if (com.active(0)) await com.plan(round, chats[0], (u) => price(opts.agents[0], u), (a) => appendFileSync(file, JSON.stringify(a) + '\n')).catch((e) => {
        const msg = (e as Error).message;
        log(`  round ${round} · planner: error ${msg}`);
        stopped = stopReason(msg, opts) ?? stopped;
      });
      if (stopped) break;
      const last = com.actions.at(-1);
      if (last?.kind === 'plan') log(`  round ${round} · planner: ${com.plans.filter(Boolean).length} assignments · $${costOf(last).toFixed(3)}`);
    }
    // Under planner rules lab 1 only plans.
    const active = opts.agents.map((_, i) => i).filter((i) => com.active(i) && !(opts.rules === 'planner' && i === 0));
    await Promise.all(active.map((i) => com.act(i, round, chats[i], (u) => price(opts.agents[i], u), (a) => {
      // The model's thinking is long (tens of thousands of tokens a turn): it goes to its own file, keyed by the
      // action's place in actions.jsonl, so the action log stays small.
      if (a.transcript.some((x) => x.reasoning)) {
        appendFileSync(join(dir, 'reasoning.jsonl'), JSON.stringify({ action: com.actions.indexOf(a), round, agent: i, reasoning: a.transcript.map((x) => x.reasoning ?? null) }) + '\n');
        for (const x of a.transcript) delete x.reasoning;
      }
      appendFileSync(file, JSON.stringify(a) + '\n');
      const solved = com.targets.filter((t) => com.solved(t.publicId)).length;
      log(`  round ${round} · agent ${i + 1} (${a.model.split('/').pop()}): ${a.kind === 'target' ? `target ${a.target}` : a.kind === 'conjecture' ? `conjecture ${a.target}` : a.kind === 'lemma' ? `lemma ${a.name ?? '?'}` : a.kind === 'pass' ? 'passed' : 'no action'} ${a.ok ? 'accepted' : 'failed'}${a.reason ? ` (${a.reason})` : ''} · $${costOf(a).toFixed(3)} · ${solved}/${com.targets.length} targets solved`);
    }).then(() => { guard.note(false); }, (e) => {
      const msg = (e as Error).message;
      log(`  round ${round} · agent ${i + 1}: error ${msg}`);
      // Kept in the log, so a lost turn is counted, not silently missing.
      const a: Action = { round, agent: i, model: opts.agents[i], kind: 'error', ok: false, reason: msg.slice(0, 500), turns: 0, usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, cost: com.spent[i] - spentBefore[i], ...(com.coord[i] > coordBefore[i] ? { coordCost: com.coord[i] - coordBefore[i] } : {}), spentAfter: com.spent[i], transcript: [], t: Date.now() } as Action;
      com.actions.push(a);
      appendFileSync(file, JSON.stringify(a) + '\n');
      // Out of credit, or the Claude subscription's usage limit: every later call fails too, so the run would only
      // look like labs giving up, and would use up its rounds on turns that never happened.
      stopped = stopReason(msg, opts) ?? guard.note(isNoReply(msg)) ?? stopped;
    })));
    com.settle(before);
  }
  if (stopped) { log(`  stopped: ${stopped}`); writeFileSync(join(dir, 'stopped.json'), JSON.stringify({ reason: stopped, round: com.actions.at(-1)?.round ?? 0 }) + '\n'); }
  const result: CommunityResult = { opts, actions: com.actions, library: com.library, earnings: com.earnings, spent: com.spent, ...(stopped ? { stopped } : {}), ledger: com.ledger, ...(opts.follow !== undefined ? { released: com.released, releases: com.releases } : {}), ...(opts.notebook ? { notebooks: com.notebooks, notebookCut: com.notebookCut } : {}) };
  result.audit = audit(result);
  if (!result.audit.ok) log(`  audit: ${result.audit.problems.join('; ')}`);
  writeFileSync(join(dir, 'result.json'), JSON.stringify(result, null, 1));
  return result;
}

export function readCommunity(runId: string): CommunityResult {
  return JSON.parse(readFileSync(join(LEAN_DIR, 'runs', runId, 'result.json'), 'utf8')) as CommunityResult;
}

/* ---------------------------------------------------------------------------- Comparing communities */


/** Targets solved by community spend, in the order actions finished. */
/** The targets a result is judged on. */
const postedCount = (r: CommunityResult) => r.opts.only?.length || domainFor(r.opts).tasks.filter((t) => t.posted).length;
export const countedOf = (r: CommunityResult) => (r.opts.counted?.length ? r.opts.counted : r.opts.only?.length ? r.opts.only : domainFor(r.opts).tasks.filter((t) => t.posted).map((t) => t.publicId));

/** Money all labs together had spent by the end of each round. Labs work at the same time, so a proof is counted with its whole round: otherwise the calls still running when it came in would be left out. */
export function moneyByRound(actions: Action[]): Map<number, number> {
  const inRound = new Map<number, number>();
  for (const a of actions) inRound.set(a.round, (inRound.get(a.round) ?? 0) + costOf(a));
  let total = 0;
  return new Map([...inRound].sort(([x], [y]) => x - y).map(([round, m]) => [round, (total += m)] as [number, number]));
}

export function progress(r: CommunityResult): [number, number][] {
  const counted = new Set(countedOf(r));
  const acts = [...r.actions].sort((a, b) => a.t - b.t);
  const solved = new Set<string>(), money = moneyByRound(r.actions);
  const pts: [number, number][] = [[0, 0]];
  for (const a of acts) {
    if (a.kind === 'target' && a.ok && a.target && counted.has(a.target)) solved.add(a.target);
    pts.push([money.get(a.round)!, solved.size]);
  }
  return pts;
}

export function stats(r: CommunityResult) {
  const lemmas = r.actions.filter((a) => a.kind === 'lemma');
  const solved = new Set(r.actions.filter((a) => a.kind === 'target' && a.ok).map((a) => a.target));
  const deepest = Math.max(0, ...[...solved].map((id) => domainFor(r.opts).tasks.find((t) => t.publicId === id)?.depth ?? 0));
  return {
    rules: r.opts.rules,
    targetsSolved: solved.size,
    countedSolved: [...solved].filter((t) => countedOf(r).includes(t!)).length,
    counted: countedOf(r).length,
    conjecturesProved: new Set(r.actions.filter((a) => a.kind === 'conjecture' && a.ok).map((a) => a.target)).size,
    /** Accepted results whose proof used another lab's result: the community building on itself. */
    /** Sharing (the simulation's β): of the lemmas proved (not trivial, not targets), the share published in the round they were proved. */
    sharedAtOnce: (() => { const xs = r.library.filter((e) => !e.target && !e.trivial); return xs.length ? xs.filter((e) => e.public && e.publishedRound === e.round).length / xs.length : null; })(),
    /** Labs choosing: the share published at once among lemmas with an explicit PUBLISH line. */
    sharedOfChosen: (() => { const xs = r.library.filter((e) => e.choice === 'yes' || e.choice === 'no'); return xs.length ? xs.filter((e) => e.choice === 'yes').length / xs.length : null; })(),
    /** Labs choosing: lemmas with an explicit PUBLISH line, and how many of them said yes (to pool runs exactly). */
    chosen: r.library.filter((e) => e.choice === 'yes' || e.choice === 'no').length,
    chosenShared: r.library.filter((e) => e.choice === 'yes').length,
    /** Labs choosing: lemmas kept private because the reply gave no PUBLISH line. */
    noChoice: r.library.filter((e) => e.choice === 'none').length,
    /** The knowledge reward by proof size: mean proof size of accepted lemmas (to spot padding). */
    lemmaSize: (() => { const xs = r.library.filter((e) => !e.target && e.size); return xs.length ? xs.reduce((a, e) => a + e.size!, 0) / xs.length : null; })(),
    /** Lemmas cited later: first proofs of lemmas (not targets, conjectures or trivial) that some result's proof used
     *  (as scripts/lean-estimates.py counts them): groundwork that was used, not only proved. */
    citedLater: (() => { const cited = new Set(r.library.flatMap((e) => e.uses)); return firstProofs(r.library).filter((e) => !e.target && !e.conjecture && !e.trivial && cited.has(`${e.ns}.${e.name}`)).length; })(),
    builtOnOthers: firstProofs(r.library).filter((e) => e.uses.some((u) => { const x = r.library.find((y) => `${y.ns}.${y.name}` === u); return x && x.author !== e.author; })).length,
    deepestTarget: deepest,
    /** Value gained: the bounties of the targets solved, by the same rule as the payouts (bountyOf). */
    value: (() => { const dom = domainFor(r.opts); return [...solved].reduce((a, id) => { const t = dom.tasks.find((x) => x.publicId === id); return a + (t ? bountyOf(dom, t) : 0); }, 0); })(),
    spent: r.actions.reduce((a, x) => a + costOf(x), 0),
    budget: r.opts.budget * r.opts.agents.length,
    actions: r.actions.length,
    lemmasAccepted: lemmas.filter((a) => a.ok && !/trivial/.test(a.reason ?? '')).length,
    /** Groundwork done twice: a lemma or posted conjecture proved again when the same statement was already proved (by the lab or another). */
    lemmasDuplicate: r.actions.filter((a) => (a.kind === 'lemma' || a.kind === 'conjecture') && /duplicate/.test(a.reason ?? '')).length,
    /** Targets proved again after another lab had already proved them. */
    targetsDuplicate: r.actions.filter((a) => a.kind === 'target' && /duplicate/.test(a.reason ?? '')).length,
    /** Replies, and those the length limit cut off (runs from 2026-11-24 record why each reply ended; earlier runs: null). */
    replies: r.actions.reduce((a, x) => a + x.transcript.length, 0),
    repliesCutOff: r.actions.some((x) => x.transcript.some((t) => t.stop !== undefined)) ? r.actions.flatMap((x) => x.transcript).filter((t) => t.stop === 'length' || t.stop === 'max_tokens').length : null,
    /** Turns lost to an error the harness could not recover from (a call that failed after its retries). */
    errors: r.actions.filter((a) => a.kind === 'error').length,
    trivial: lemmas.filter((a) => /trivial/.test(a.reason ?? '')).length,
    failed: r.actions.filter((a) => a.kind !== 'plan' && a.kind !== 'error' && !a.ok && !/duplicate|trivial/.test(a.reason ?? '')).length,
    /** Planner rounds whose reply gave no usable `LAB n:` line. */
    plansUnusable: r.actions.filter((a) => a.kind === 'plan' && !a.ok).length,
    published: r.library.filter((e) => e.public).length,
    neverPublished: r.library.filter((e) => !e.public).length,
    earnings: r.earnings,
    /** Labs of different strength: results per kind of lab (empty without kinds). */
    byKind: statsByKind(r, costOf),
  };
}

/** When a test started: its first action. */
const firstAt = (rs: CommunityResult[]) => { const ts = rs.flatMap((r) => r.actions.map((a) => a.t)).filter(Boolean); return ts.length ? new Date(Math.min(...ts)).toISOString() : undefined; };

export function writeCommunityComparison(id: string, runs: { runId: string; result: CommunityResult }[], note = '', standIn = false): string {
  const who = standIn ? 'stand-in agents' : 'real agents';
  const dir = join(RESULTS_DIR, 'community', id);
  mkdirSync(join(dir, 'figures'), { recursive: true });
  const curves = runs.map((x) => ({ ...x, pts: progress(x.result), st: stats(x.result) }));
  const label = (rules: Rules) => (rules === 'oso' ? 'OSO' : 'Traditional');
  const maxX = Math.max(...curves.map((c) => c.st.budget), 1e-6);
  const money = runs.every((x) => charged(x.result)) ? 'as charged' : 'at list prices';
  writeFileSync(join(dir, 'figures', 'progress.svg'), lineChart({
    title: `Targets solved for the money: ${who}, OSO vs traditional`,
    subtitle: `Same agents and budget ($${maxX.toFixed(2)} ${money}); Lean checks every proof.`,
    xLabel: 'Dollars spent by the community', yLabel: 'Targets solved',
    series: curves.map((c) => ({ name: label(c.result.opts.rules), slot: c.result.opts.rules === 'oso' ? 2 : 1, points: c.pts })) as never,
    x: [0, maxX], y: [0, 8], xTicks: [0, maxX / 4, maxX / 2, (3 * maxX) / 4, maxX], yTicks: [0, 2, 4, 6, 8],
    format: { x: (v) => `$${v.toFixed(2)}`, y: (v) => String(v) },
  }));
  const o = runs[0].result.opts;
  const rows = curves.map((c) => ({
    rules: label(c.result.opts.rules), 'targets solved': `${c.st.targetsSolved} of ${postedCount(c.result)}`, 'deepest target': c.st.deepestTarget,
    spent: `$${c.st.spent.toFixed(2)} of $${c.st.budget.toFixed(2)}`, 'value gained': c.st.value, 'ROI (value per $)': c.st.spent > 0 ? Math.round(c.st.value / c.st.spent) : '–', actions: c.st.actions, 'lemmas accepted': c.st.lemmasAccepted,
    'lemmas proved twice': c.st.lemmasDuplicate, 'targets proved twice': c.st.targetsDuplicate, trivial: c.st.trivial, 'failed attempts': c.st.failed, 'never published': c.st.neverPublished,
  }));
  const cols = Object.keys(rows[0] ?? {});
  const table = [`| ${cols.join(' | ')} |`, `| ${cols.map(() => '---').join(' | ')} |`, ...rows.map((r) => `| ${cols.map((c) => (r as Record<string, unknown>)[c]).join(' | ')} |`)].join('\n');
  const oso = curves.find((c) => c.result.opts.rules === 'oso')?.st, trad = curves.find((c) => c.result.opts.rules === 'traditional')?.st;
  const verdict = oso && trad
    ? oso.targetsSolved > trad.targetsSolved ? `**For the same money, the OSO community solved ${oso.targetsSolved} targets and the traditional one ${trad.targetsSolved}.**`
      : oso.targetsSolved < trad.targetsSolved ? `**For the same money, the traditional community solved ${trad.targetsSolved} targets and the OSO one ${oso.targetsSolved}.**`
      : `**Both communities solved ${oso.targetsSolved} targets for the same money.**`
    : '';
  const md = `# ${standIn ? 'Stand-in' : 'Real'} agents, OSO vs traditional: ${id}

${verdict} ${note}

![Targets solved for the money](figures/progress.svg)

${table}

- **Agents:** ${o.agents.map((m, i) => `agent ${i + 1}: \`${m}\``).join(', ')}; each with $${o.budget} ${money}; reasoning effort ${o.effort}.
- **Each round,** every agent with budget left takes one action: prove a target, or state and prove a new lemma; up to ${o.repairs} repairs on Lean's errors.
- **Traditional:** lemmas stay private until their author proves a target; the target and the lemmas it rests on are then published and the author takes the bounty. **OSO:** every idea is published at once; mint ${o.mint}${o.c !== undefined ? `, c = ${o.c}` : ''}, α = ${o.alpha}.
- **Duplicated work:** a lemma proved again when another agent already had it (privately, under traditional rules), or a target solved twice, for example by two agents in the same round. **Trivial:** one basic tactic proves it; it can be cited but earns no mint. **Agents may pass** when nothing seems worth their budget, and keep the rest.
- **One run per setting:** results vary from run to run; several runs are needed before reading much into a difference.

Runs: ${runs.map((x) => x.runId).join(', ')}. Transcripts are not in this repository.
`;
  if (!standIn) writeCard(dir, {
    ranAt: firstAt(runs.map((x) => x.result)),
    id, kind: 'race', date: new Date(Math.min(...runs.map((x) => x.result.actions[0]?.t ?? Date.now()))).toISOString().slice(0, 10), title: 'First AI test, OSO vs traditional',
    design: { question: 'For the same money, does an OSO community of AI agents solve more targets than a traditional one?', compare: 'traditional rules and OSO rules', fixed: `the same ${o.agents.length} agents, $${o.budget} each, no personas`, measure: 'targets solved', better: 'higher', runs: '1 run per side' },
    answer: verdict.replace(/\*\*/g, ''), table: rows.map((r) => ({ rules: r.rules, 'targets solved': r['targets solved'], spent: r.spent, 'ROI (value per $)': r['ROI (value per $)'], 'lemmas accepted': r['lemmas accepted'], 'lemmas proved twice': r['lemmas proved twice'], 'targets proved twice': r['targets proved twice'] })),
    caveats: ['One run per side: no verdict either way.', ...(note ? [note] : [])],
    page: `results/community/${id}/summary.md`,
    chart: `results/community/${id}/figures/progress.svg`,
  }, md.replace(/^# .*\n/, '').replace(/!\[[^\]]*\]\(figures\/progress\.svg\)\n*/, ''));
  else writeFileSync(join(dir, 'summary.md'), md);
  writeFileSync(join(dir, 'data.json'), JSON.stringify({ id, runs: runs.map((x) => x.runId), stats: curves.map((c) => c.st), curves: curves.map((c) => ({ rules: c.result.opts.rules, points: c.pts })) }, null, 1) + '\n');
  return dir;
}

/* ------------------------------------------------------------------------- A series of repeated races */

export interface Pair { rep: number; traditional: CommunityResult; oso: CommunityResult }
type Side = keyof Omit<Pair, 'rep'>;

/**
 * Several races with the same design, summarized on the measure fixed in advance: counted targets
 * solved for the same budget, mean and spread over runs; verdict against two standard errors.
 */
export interface RaceDesign { /** Set when the result must not be used, with the reason. */ invalid?: string; title?: string; question?: string; compare?: string; fixed?: string; caveats?: string[]; prose?: string; primary?: { kind: 'spendTo'; k: number } }

/** Spend at which a run first had k counted targets solved (null if never). */
export function spendTo(r: CommunityResult, k: number): number | null {
  const p = progress(r).find(([, y]) => y >= k);
  return p ? p[0] : null;
}

export function writeRaceSeries(id: string, pairs: Pair[], designIn: string | RaceDesign): string {
  const dsg: RaceDesign = typeof designIn === 'string' ? { prose: designIn } : designIn;
  const design = dsg.prose ?? '';
  const dir = join(RESULTS_DIR, 'community', id);
  mkdirSync(join(dir, 'figures'), { recursive: true });
  const mean = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / Math.max(1, xs.length);
  const sd = (xs: number[]) => { const m = mean(xs); return Math.sqrt(xs.reduce((a, b) => a + (b - m) ** 2, 0) / Math.max(1, xs.length - 1)); };
  const side = (k: Side) => pairs.map((p) => stats(p[k]));
  const T = side('traditional'), O = side('oso');
  const counted = countedOf(pairs[0].oso);
  const priced = pairs.every((p) => charged(p.oso) && charged(p.traditional)) ? 'as charged' : 'at list prices';
  const stoppedRuns = pairs.flatMap((p) => [p.traditional, p.oso]).filter((r) => r.stopped);
  const invalid = dsg.invalid ?? (stoppedRuns.length ? `${stoppedRuns.length} run(s) stopped early (${stoppedRuns[0].stopped}).` : undefined);
  const m = (xs: { [k: string]: unknown }[], key: string) => mean(xs.map((x) => Number(x[key])));
  const se = (xs: number[]) => (xs.length > 1 ? sd(xs) / Math.sqrt(xs.length) : Infinity);
  const tC = T.map((x) => x.countedSolved), oC = O.map((x) => x.countedSolved);
  const diff = mean(oC) - mean(tC), margin = 2 * Math.hypot(se(oC), se(tC));
  let verdict = pairs.length < 2 ? 'one run per side: no verdict'
    : diff > margin ? 'OSO ahead' : diff < -margin ? 'traditional ahead' : 'no clear difference';
  // Main measure, when declared: money spent to solve k targets that count (a run that never does counts as its whole budget).
  const primaryK = dsg.primary?.kind === 'spendTo' ? dsg.primary.k : null;
  const budgetOf = (r: CommunityResult) => r.opts.budget * r.opts.agents.length;
  const spendK = (side: Side) => pairs.map((p) => spendTo(p[side], primaryK ?? 1) ?? budgetOf(p[side]));
  const reachedK = (side: Side) => pairs.filter((p) => spendTo(p[side], primaryK ?? 1) !== null).length;
  const tS = spendK('traditional'), oS = spendK('oso');
  if (primaryK !== null && pairs.length > 1) {
    const d = mean(tS) - mean(oS), mg = 2 * Math.hypot(se(oS), se(tS));
    verdict = d > mg ? 'OSO ahead' : d < -mg ? 'traditional ahead' : 'no clear difference';
  }
  // Chart: every run's curve, thin; OSO orange, traditional blue.
  const budget = pairs[0].oso.opts.budget * pairs[0].oso.opts.agents.length;
  const W = 760, H = 380, l = 56, rt = 170, tp = 70, bt = 48, pw = W - l - rt, ph = H - tp - bt, Y = counted.length;
  const sx = (x: number) => l + (x / budget) * pw, sy = (y: number) => tp + ph - (y / Math.max(1, Y)) * ph;
  let svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Counted targets solved for the money, every run"><style>
  .bg{fill:#fcfcfb} text{fill:#0b0b0b;font-family:Helvetica,Arial,sans-serif} .s{fill:#52514e;font-size:12px} .g{stroke:#e6e5e1} .o{stroke:#eb6834} .t{stroke:#2a78d6} .of{fill:#eb6834} .tf{fill:#2a78d6}
  @media (prefers-color-scheme: dark){.bg{fill:#1a1a19} text{fill:#fff} .s{fill:#c3c2b7} .g{stroke:#34332f} .o{stroke:#d95926} .t{stroke:#3987e5} .of{fill:#d95926} .tf{fill:#3987e5}}</style>
  <rect class="bg" width="${W}" height="${H}" rx="8"/><text x="${l}" y="28" font-size="16" font-weight="700">Targets that count, by money spent (${pairs.length} run${pairs.length > 1 ? 's' : ''} per side)</text>
  <rect class="of" x="${l}" y="40" width="12" height="10" rx="2"/><text class="of" x="${l + 17}" y="49" font-size="12" font-weight="700">OSO</text><rect class="tf" x="${l + 60}" y="40" width="12" height="10" rx="2"/><text class="tf" x="${l + 77}" y="49" font-size="12" font-weight="700">Traditional</text><text class="s" x="${l + 160}" y="49">each line is one run</text>`;
  for (let y = 0; y <= Y; y++) svg += `<line class="g" x1="${l}" x2="${l + pw}" y1="${sy(y)}" y2="${sy(y)}"/><text class="s" x="${l - 8}" y="${sy(y) + 4}" text-anchor="end">${y}</text>`;
  for (const k of [0, 0.25, 0.5, 0.75, 1]) svg += `<text class="s" x="${sx(budget * k)}" y="${tp + ph + 18}" text-anchor="middle">$${(budget * k).toFixed(2)}</text>`;
  svg += `<text class="s" x="${l + pw / 2}" y="${H - 10}" text-anchor="middle">Dollars spent by the community (list prices)</text>`;
  for (const p of pairs) for (const k of ['traditional', 'oso'] as Side[]) {
    const pts = progress(p[k]);
    let d = ''; pts.forEach(([x, y], i) => { d += i ? ` H${sx(x).toFixed(1)} V${sy(y).toFixed(1)}` : `M${sx(x).toFixed(1)} ${sy(y).toFixed(1)}`; });
    svg += `<path d="${d}" fill="none" class="${k === 'oso' ? 'o' : 't'}" stroke-width="1.8" stroke-opacity="0.6"><title>${k === 'oso' ? 'OSO' : 'Traditional'}, run ${p.rep}: ${pts.at(-1)![1]} for $${pts.at(-1)![0].toFixed(2)}</title></path>`;
  }
  const ends: [number, string, string][] = [[sy(mean(oC)), `OSO: ${mean(oC).toFixed(1)} on average`, 'of'], [sy(mean(tC)), `Traditional: ${mean(tC).toFixed(1)}`, 'tf']];
  ends.sort((a, b) => a[0] - b[0]); if (ends[1][0] - ends[0][0] < 16) ends[1][0] = ends[0][0] + 16;
  for (const [y, t, c] of ends) svg += `<circle class="${c}" cx="${l + pw + 10}" cy="${y}" r="4"/><text class="${c}" x="${l + pw + 18}" y="${y + 4}" font-size="12" font-weight="700">${t}</text>`;
  writeFileSync(join(dir, 'figures', 'progress.svg'), svg + '</svg>');

  const f1 = (x: number) => x.toFixed(1), f2 = (x: number) => x.toFixed(2);
  const ms = (xs: number[]) => `${f1(mean(xs))} ± ${f1(sd(xs))}`;
  const rows = [['traditional', T], ['oso', O]].map(([k, S]) => {
    const st = S as ReturnType<typeof stats>[];
    return `| ${k === 'oso' ? 'OSO' : 'Traditional'} | ${ms(st.map((x) => x.countedSolved))} of ${counted.length} | ${ms(st.map((x) => x.targetsSolved))} of ${postedCount(pairs[0].oso)} | $${f2(m(st, 'spent'))} | ${ms(st.map((x) => x.conjecturesProved))} | ${ms(st.map((x) => x.lemmasDuplicate))} | ${ms(st.map((x) => x.builtOnOthers))} |`;
  });
  const perRun = pairs.map((p, n) => `| ${p.rep} | ${T[n].countedSolved} | $${f2(T[n].spent)} | ${O[n].countedSolved} | $${f2(O[n].spent)} | ${T[n].lemmasDuplicate} | ${O[n].lemmasDuplicate} | ${O[n].builtOnOthers} |`);
  const o = pairs[0].oso.opts;
  const md = `# Real agents, OSO vs traditional: ${id}

**${verdict === 'OSO ahead' ? `OSO ahead: ${f1(mean(oC))} against ${f1(mean(tC))} targets that count (${pairs.length} runs each).`
    : verdict === 'traditional ahead' ? `Traditional ahead: ${f1(mean(tC))} against ${f1(mean(oC))} targets that count (${pairs.length} runs each).`
    : verdict === 'no clear difference' ? `No clear difference: OSO ${f1(mean(oC))}, traditional ${f1(mean(tC))} targets that count (${pairs.length} runs each).`
    : `One run per side: OSO ${f1(mean(oC))}, traditional ${f1(mean(tC))} counted targets; too few runs for a verdict.`}**

The verdict compares the mean number of counted targets solved against two standard errors. The measure and the design were fixed before the runs.

![Counted targets solved for the money](figures/progress.svg)

| rules | counted targets solved | all targets | spent (mean) | conjectures proved | lemmas proved twice | built on another agent's idea |
| --- | --- | --- | --- | --- | --- | --- |
${rows.join('\n')}

Values are mean ± standard deviation over runs.

## The design, fixed in advance

${design}

- **Counted targets:** ${counted.join(', ')}. The others are warm-ups: solved, they are reported but do not count.
- **Agents:** ${o.agents.map((mdl, i) => `agent ${i + 1}: \`${mdl}\`${o.personaNames?.[i] ? ` as ${o.personaNames[i]}` : ''}`).join('; ')}. The same agents and personas on both sides.
- **Budget:** $${o.budget} per agent ${priced}; up to ${o.rounds} rounds. **Posted conjectures:** ${o.conjectures?.length ?? 0}, bounty ${o.conjectureBounty ?? 1} each; their ids (K1, …) are neutral, and their statements are given to the agents but not listed here.
- **Rules:** traditional: ideas private until their agent proves a target, then published with it; OSO: everything published at once, α = ${o.alpha}${o.c !== undefined ? `, c = ${o.c}` : ''}, mint ${o.mint}.

## Every run

| run | traditional: counted | spent | OSO: counted | spent | traditional: lemmas twice | OSO: lemmas twice | OSO built on others |
| --- | --- | --- | --- | --- | --- | --- | --- |
${perRun.join('\n')}

Transcripts are not in this repository.
`;
  // Exploratory measures, computed the same way for every series and labelled as such.
  const ks = Array.from({ length: counted.length }, (_, i) => i + 1);
  const explore = ks.map((k) => {
    const cell = (side: Side) => {
      const xs = pairs.map((p) => spendTo(p[side], k)).filter((x): x is number => x !== null);
      return xs.length ? `$${(xs.reduce((a, b) => a + b, 0) / xs.length).toFixed(2)} (${xs.length} of ${pairs.length} runs)` : 'never';
    };
    return { 'counted targets': k, traditional: cell('traditional'), OSO: cell('oso') };
  }).filter((r) => r.traditional !== 'never' || r.OSO !== 'never');
  const budgetUse = (m(T, 'spent') + m(O, 'spent')) / 2 / budget;
  const money = (x: number) => `$${x.toFixed(2)}`;
  const answer = primaryK === null ? md.split('\n').find((l) => l.startsWith('**'))!.replace(/\*\*/g, '')
    : `${verdict === 'OSO ahead' ? 'OSO ahead' : verdict === 'traditional ahead' ? 'Traditional ahead' : verdict === 'no clear difference' ? 'No clear difference' : 'One run per side'}: OSO solved ${primaryK} targets that count for ${money(mean(oS))} on average, traditional for ${money(mean(tS))} (${reachedK('oso')} and ${reachedK('traditional')} of ${pairs.length} runs got there).`;
  writeCard(dir, {
    ranAt: firstAt(pairs.flatMap((p) => [p.traditional, p.oso])),
    id, kind: 'race', date: new Date().toISOString().slice(0, 10), title: dsg.title ?? `AI models, OSO vs traditional (${id})`,
    design: {
      question: dsg.question ?? 'For the same money, does an OSO community of AI agents solve more of the counted targets than a traditional one?',
      compare: dsg.compare ?? 'traditional rules and OSO rules',
      fixed: dsg.fixed ?? `the same ${o.agents.length} agents and personas, $${o.budget} each, ${o.conjectures?.length ?? 0} posted conjectures`,
      measure: primaryK === null ? `targets solved, counting ${counted.join(', ')}` : `money spent to solve ${primaryK} of the targets that count (${counted.join(', ')}); a run that never does counts as its whole budget`,
      better: primaryK === null ? 'higher' : 'lower', runs: `${pairs.length} run${pairs.length > 1 ? 's' : ''} per side`,
    },
    answer,
    table: [['Traditional', T], ['OSO', O]].map(([name, S]) => {
      const st = S as ReturnType<typeof stats>[];
      const sp = name === 'OSO' ? oS : tS;
      return { rules: name as string, ...(primaryK !== null ? { [`money to ${primaryK} targets`]: `$${f2(mean(sp))} ± ${f2(sd(sp))}` } : {}), 'targets that count': `${ms(st.map((x) => x.countedSolved))} of ${counted.length}`, 'all targets': `${ms(st.map((x) => x.targetsSolved))} of 8`, spent: `$${f2(m(st, 'spent'))}`, 'ROI (value per $)': ms(st.map((x) => (x.spent > 0 ? x.value / x.spent : 0))), 'work done twice': ms(st.map((x) => x.lemmasDuplicate)), "used another agent's idea": ms(st.map((x) => x.builtOnOthers)) };
    }),
    caveats: [
      ...(dsg.caveats ?? []),
      ...(budgetUse < 0.7 ? [`Budgets were not binding: the communities spent ${Math.round(budgetUse * 100)}% of theirs on average, because agents passed.`] : []),
      'Values are mean ± standard deviation over runs.',
    ],
    cost: `$${(T.reduce((a, x) => a + x.spent, 0) + O.reduce((a, x) => a + x.spent, 0)).toFixed(2)} ${priced}`,
    ...(invalid ? { invalid } : {}),
    page: `results/community/${id}/summary.md`,
    chart: `results/community/${id}/figures/progress.svg`,
  }, `
**Exploratory** (not fixed in advance): mean spend at which a run had k counted targets solved.

${[`| ${Object.keys(explore[0] ?? { k: 1 }).join(' | ')} |`, `| ${Object.keys(explore[0] ?? { k: 1 }).map(() => '---').join(' | ')} |`, ...explore.map((r) => `| ${Object.values(r).join(' | ')} |`)].join('\n')}

${md.slice(md.indexOf('## The design'))}`);
  writeFileSync(join(dir, 'data.json'), JSON.stringify({ id, verdict, counted, runs: pairs.map((p, n) => ({ rep: p.rep, traditional: T[n], oso: O[n] })) }, null, 1) + '\n');
  return dir;
}
