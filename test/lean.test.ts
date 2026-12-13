// The Lean pilot's harness. Parsing and the banned-text screen run everywhere; the checks that need
// Lean and the private reference proofs run only where they exist (not in CI).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { join } from 'node:path';
import { banned, checkFile, parseAxioms, parseErrors } from '../src/lean/checker.ts';
import { extractProof } from '../src/lean/agent.ts';
import { leanReady } from '../src/lean/tasks.ts';
import { Community, LEAN_REWARDS, parseReply, progress, proofBody, spendTo, type CommunityOptions, type CommunityResult } from '../src/lean/community.ts';
import { medianDiff, medianRange, reachK } from '../src/lean/societies.ts';
import { MODEL_VERSION } from '../src/engine/version.ts';

test('the screen rejects unsound, unsafe and banned proofs', () => {
  assert.deepEqual(banned(':= by simp [u]'), []);
  assert.ok(banned(':= by sorry').length);
  assert.ok(banned(':= by native_decide').length);
  assert.ok(banned(':= by grind').length);
  assert.deepEqual(banned(':= by grind', true), []);
  assert.ok(banned(':= by simp\n#eval IO.println "x"').length);
  assert.ok(banned(':= by simp\n\ntheorem other : True := trivial').length);
  assert.ok(banned(':= by exact?').length);
  assert.ok(banned('by simp').length, 'must start with := or |');
  assert.deepEqual(banned('  | 0 => rfl\n  | n + 1 => by simp'), []);
});

test('money to a count of targets includes the whole round that reached it', () => {
  const act = (round: number, t: number, cost: number, target?: string) => ({ round, t, cost, kind: target ? 'target' : 'lemma', ok: true, target });
  const run = { opts: { counted: ['A', 'B'] }, actions: [act(1, 1, 0.1, 'A'), act(1, 2, 0.3), act(2, 3, 0.2, 'B'), act(2, 4, 0.4)] } as unknown as CommunityResult;
  assert.equal(Number(spendTo(run, 1)!.toFixed(3)), 0.4);
  assert.equal(Number(spendTo(run, 2)!.toFixed(3)), 1);
  assert.equal(spendTo(run, 3), null);
  assert.deepEqual(progress(run).map(([, y]) => y), [0, 1, 1, 2, 2]);
});

test('the count of targets is the highest more than half the runs of every setup reach, and not reached stays not reached', () => {
  const reach = (k: number) => ({ opts: { counted: ['A', 'B', 'C'] }, actions: ['A', 'B', 'C'].slice(0, k).map((target, n) => ({ round: n + 1, t: n, cost: 0.1, kind: 'target', ok: true, target })) }) as unknown as CommunityResult;
  assert.equal(reachK([[reach(3), reach(3), reach(1)], [reach(2), reach(3), reach(3)]], 3), 3);
  assert.equal(reachK([[reach(3), reach(1), reach(1)], [reach(2), reach(3), reach(3)]], 3), 1);
  assert.equal(medianRange([1, 2, Infinity])[0], 2);
  assert.equal(medianRange([1, Infinity, Infinity])[0], Infinity);
  assert.match(medianDiff([1, 1, 1, 1, 1, 1], [2, 2, 2, 2, 2, 2]), /^−\$1\.000 \(95% range −\$1\.000 to −\$1\.000\)$/);
});

test('replies are read however the lab formats them, and the screen still applies', () => {
  const fence = '```';
  const proof = (t: string) => { const { code } = parseReply(t); return code && proofBody(code); };
  assert.equal(proof(`ACTION: target C3\n${fence}lean\n:= by simp\n${fence}`), ':= by simp');
  assert.equal(proof('ACTION: target C3\n:= by\n  simp'), ':= by\n  simp', 'no fence');
  assert.equal(proof(`${fence}lean\nACTION: target C3\n:= by simp\n${fence}`), ':= by simp', 'action inside the fence');
  assert.equal(proof(`ACTION: target C3\n${fence}lean\n:= by simp`), ':= by simp', 'fence never closed');
  assert.equal(proof(`ACTION: target C3\n${fence}lean\nnamespace OSO\nnamespace M2\n\ntheorem attempt (x : M2) : x = x := by\n  rfl\n\nend M2\nend OSO\n${fence}`), ':= by\n  rfl', 'namespaces');
  assert.equal(proof(`ACTION: target C3\n${fence}lean\nby simp\n${fence}`), ':= by simp', 'bare by');
  assert.equal(proof(`ACTION: target C3\n${fence}lean\ntheorem foo (a : Nat) : a = a := by rfl\n${fence}`), ':= by rfl', 'another name');
  assert.equal(parseReply('ACTION: lemma\ntheorem foo : 1 = 1 := rfl').code, 'theorem foo : 1 = 1 := rfl', 'lemma without a fence');
  assert.equal(parseReply('I will think about it.').action, null);
  assert.equal(parseReply('I will think about it.').code, null);
  // Only matching outer namespace lines go; anything else reaches the screen as written.
  assert.ok(banned(proof(`ACTION: target C3\n${fence}lean\nnamespace OSO\n:= by simp\nend Other\n${fence}`)!).length);
  assert.ok(banned(proof(`ACTION: target C3\n${fence}lean\n:= by simp\n\ntheorem other : True := trivial\n${fence}`)!).length);
  assert.ok(banned(proof('ACTION: target C3\n:= by sorry')!).length);
});

test("axioms and errors are read from Lean's output", () => {
  assert.deepEqual(parseAxioms("'OSO.attempt' depends on axioms: [propext, OSO.lemA]"), ['propext', 'OSO.lemA']);
  assert.deepEqual(parseAxioms("'OSO.attempt' does not depend on any axioms"), []);
  assert.equal(parseAxioms('nothing'), null);
  const out = 'x/check.lean:12:4: error: unknown identifier \'foo\'\nmore detail\nx/check.lean:20:0: error: other\n';
  assert.deepEqual(parseErrors(out, 11, 3), ["line 2 of your proof, column 4: unknown identifier 'foo'\nmore detail", 'in the statement: other']);
  const coded = "x/check.lean:52:20: error(lean.unknownIdentifier): Unknown identifier `congrArg₂`\n'OSO.attempt' depends on axioms: [propext, sorryAx]\n";
  assert.deepEqual(parseErrors(coded, 50, 10), ['line 3 of your proof, column 20: Unknown identifier `congrArg₂`']);
});

test('the checked file states the library as axioms and the attempt in its namespace', () => {
  const { text, firstProofLine } = checkFile({ ns: 'OSO', signature: ': ∀ n, 0 < u (n + 1)' }, ':= by\n  simp', [
    { name: 'OSO.lemB', ns: 'OSO', short: 'lemB', signature: ': ∀ n : Nat, 0 < n + 1' },
  ]);
  assert.match(text, /^import Problems\.Defs\n/);
  assert.match(text, /axiom lemB : ∀ n : Nat, 0 < n \+ 1/);
  assert.equal(text.split('\n')[firstProofLine - 1], ':= by');
  assert.match(text, /#print axioms OSO\.attempt/);
});

test('proofs are taken from the last lean block, without a repeated statement', () => {
  assert.equal(extractProof('Here:\n```lean\n:= by simp\n```'), ':= by simp');
  assert.equal(extractProof('```lean\ntheorem attempt (n : Nat) : n = n := by rfl\n```'), ':= by rfl');
  assert.equal(extractProof('no code'), null);
});

test('with Lean: the checker accepts a proof, rejects a wrong one, and reports what it used', { skip: !leanReady() }, async () => {
  const { check } = await import('../src/lean/checker.ts');
  // Examples only: these are not lemmas of the problem set.
  const lib = [{ name: 'OSO.lemC', ns: 'OSO', short: 'lemC', signature: ': ∀ n : Nat, n ≤ n + 1' }];
  const task = { ns: 'OSO', signature: '(n : Nat) : n ≤ n + 2' };
  const good = await check(task, ':= Nat.le_trans (lemC n) (lemC (n + 1))', { library: lib });
  assert.ok(good.ok, good.errors.join('\n'));
  assert.deepEqual(good.uses, ['OSO.lemC']);
  const bad = await check(task, ':= lemC n', { library: lib });
  assert.ok(!bad.ok && bad.errors.length);
  const hidden = await check(task, ':= Nat.le_trans (lemD (Nat.le_succ n)) (lemC _)', { library: lib });
  assert.ok(!hidden.ok, 'a lemma outside the library is unknown');
});

test('with Lean: an attempt repairs a rejected proof using the error messages', { skip: !leanReady() }, async () => {
  const { attempt } = await import('../src/lean/agent.ts');
  // A made-up task (not from the problem set): the first reply is wrong, the second fixes it.
  const task = { ns: 'OSO', signature: '(n : Nat) : n + 0 = n' } as unknown as Parameters<typeof attempt>[0];
  const replies = ['```lean\n:= by exact rfl rfl\n```', '```lean\n:= by simp\n```'];
  const seen: string[] = [];
  const r = await attempt(task, [], async (_s, messages) => {
    seen.push(String(messages[messages.length - 1].content));
    const text = replies.shift()!;
    return { text, content: text, usage: { input: 1, output: 1, cacheRead: 0, cacheWrite: 0 }, stop: 'end_turn' };
  });
  assert.ok(r.ok);
  assert.equal(r.turns.length, 2);
  assert.match(seen[1], /Lean rejected the proof/);
});

test('a lemma declaration splits into name, statement and proof', async () => {
  const { parseLemma } = await import('../src/lean/community.ts');
  assert.deepEqual(parseLemma('theorem foo (n : Nat) : n + 0 = n := by simp'), { name: 'foo', signature: '(n : Nat) : n + 0 = n', proof: ':= by simp' });
  assert.equal(parseLemma('theorem foo : ∀ n, P n\n  | 0 => h0\n  | n + 1 => hs')?.proof, '  | 0 => h0\n  | n + 1 => hs');
  assert.equal(parseLemma('def foo := 1'), null);
});

test('with Lean: communities run, and under OSO results are shared while traditional labs duplicate', { skip: !leanReady() }, async () => {
  const { runCommunity, referenceAgent } = await import('../src/lean/community.ts');
  const base = { agents: ['a', 'b', 'c'], budget: 0.12, rounds: 12, repairs: 0, alpha: 0.8, mint: 1, effort: 'low' as const, allowGrind: true };
  const { mkdtempSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const root = mkdtempSync(`${tmpdir()}/oso-community-`);
  const run = (rules: 'traditional' | 'oso') => runCommunity({ ...base, rules }, (com, i) => referenceAgent(com, i), () => 0.01, `test-community-${rules}`, () => {}, root);
  const [trad, oso] = [await run('traditional'), await run('oso')];
  assert.ok(oso.library.filter((e) => !e.public).length < trad.library.filter((e) => !e.public).length, 'OSO publishes; traditional keeps lemmas private');
  const solved = (r: typeof oso) => new Set(r.actions.filter((a) => a.kind === 'target' && a.ok).map((a) => a.target)).size;
  assert.ok(solved(oso) >= solved(trad));
  assert.ok(oso.earnings.some((e) => e > 0));
});

test('a community stops, marked, when the key runs out of credit', async () => {
  const { runCommunity } = await import('../src/lean/community.ts');
  const { mkdtempSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const root = mkdtempSync(`${tmpdir()}/oso-credit-`);
  let calls = 0;
  const broke = async () => { calls++; throw new Error('OpenRouter 402: This request would exceed your available credits'); };
  const r = await runCommunity({ rules: 'oso', agents: ['a', 'b'], budget: 1, rounds: 10, repairs: 0, alpha: 0.8, mint: 1, effort: 'low' }, () => broke, () => 0, 'test-credit', () => {}, root);
  assert.equal(r.stopped, 'out of credit');
  assert.equal(calls, 2, 'no round after the first refusal');
});

test('with Lean: race designs suggest counted targets from the pilot and post their lemmas as conjectures', { skip: !leanReady() }, async () => {
  const design = await import('../src/viewer/design.ts');
  const direct = design.conjecturesFor(['A3'], 'direct');
  const all = design.conjecturesFor(['A5'], 'all');
  assert.ok(direct.length >= 1 && direct.every((id) => /^[ABCX]-\d\d$/.test(id)), 'lemmas only, by public id');
  assert.ok(all.length > design.conjecturesFor(['A5'], 'direct').length, 'every lemma a target rests on includes its direct ones and more');
  assert.deepEqual(design.conjecturesFor(['A3'], 'none'), []);
  const s = design.suggestCounted('no-such/model');
  assert.equal(s.run, null);
});

test('earlier runs: flow-back split by what each used result cost to prove, equally when a cost is unknown', async () => {
  const { Community } = await import('../src/lean/community.ts');
  const w = (costs: (number | undefined)[]) => Community.prototype.weights.call({ opts: {} }, costs.map((cost) => ({ cost })) as never);
  assert.deepEqual(w([1, 3]), [0.25, 0.75]);
  assert.deepEqual(w([1, undefined]), [0.5, 0.5]);
  assert.deepEqual(w([]), []);
});

test('the Lean runs\' rewards were checked against the current simulation model', () => {
  assert.equal(LEAN_REWARDS.checkedAgainst, MODEL_VERSION,
    `the simulation is now model v${MODEL_VERSION}: compare the Lean rewards (LEAN_REWARDS in src/lean/community.ts) with it, update the gaps, and set checkedAgainst`);
  // Each reward setting says how it differs, so summaries can.
  for (const knowledge of ['off', 'flat-mint'] as const) assert.ok(LEAN_REWARDS.gaps({ knowledge }).every((g) => g.length > 20));
});

test('with the knowledge reward off, a new result earns nothing and the prompt says so', async () => {
  const { Community, mintOf } = await import('../src/lean/community.ts');
  const base = { rules: 'oso' as const, agents: ['a', 'b'], budget: 1, rounds: 1, repairs: 0, alpha: 0.8, mint: 1, effort: 'low' as const };
  assert.equal(mintOf({ ...base, knowledge: 'off' }), 0);
  assert.equal(mintOf(base), 1); // runs from before the setting existed: the old flat mint
  for (const rules of ['oso', 'shared', 'traditional', 'independent', 'planner'] as const) {
    const off = new Community({ ...base, rules, knowledge: 'off' }).systemPrompt(1), old = new Community({ ...base, rules }).systemPrompt(1);
    assert.doesNotMatch(off, /mint/, rules);
    assert.match(old, /mint of 1/, rules);
  }
});

test('the plain planner gets no strategy advice and no failure reports', () => {
  const base = { agents: ['a', 'b', 'c', 'd'], budget: 1, rounds: 5, repairs: 2, rules: 'planner', alpha: 1, mint: 1, knowledge: 'off', split: 'lines-saved', effort: 'medium', mayStop: false, counted: [] } as unknown as CommunityOptions;
  const failed = { round: 1, agent: 1, kind: 'lemma', ok: false, reason: 'not accepted', name: 'x', turns: 1, usage: {}, transcript: [], t: 1 } as never;
  for (const [plain, has] of [[false, true], [true, false]] as const) {
    const com = new Community({ ...base, plainPlanner: plain });
    com.actions.push(failed);
    assert.equal(com.plannerSystem().includes('A good plan'), has);
    assert.equal(com.plannerPrompt(2).includes('Last round'), has);
  }
});

test('every setup states its rules in the same three lines; only the rule lines differ', async () => {
  const { Community } = await import('../src/lean/community.ts');
  const base = { agents: ['a', 'b', 'c', 'd'], budget: 1, rounds: 1, repairs: 0, mint: 1, effort: 'low' as const, knowledge: 'off' as const };
  const lines = (rules: 'shared' | 'oso' | 'traditional', alpha: number) => new Community({ ...base, rules, alpha }).systemPrompt(1).split('\n');
  const shared = lines('shared', 1), oso = lines('oso', 0.2), trad = lines('traditional', 1);
  const diff = (a: string[], b: string[]) => a.filter((l, n) => l !== b[n]);
  assert.equal(shared.length, oso.length);
  assert.equal(shared.length, trad.length);
  // Shared library and OSO differ only in the name and how bounties are paid; shared and traditional only in the name and who sees what.
  assert.deepEqual(diff(shared, oso).map((l) => l.split(':')[0]), ['How this community works (shared library)', '- Bounties']);
  assert.deepEqual(diff(shared, trad).map((l) => l.split(':')[0]), ['How this community works (shared library)', '- Seeing results']);
  assert.match(oso.join('\n'), /keeps 20%/);
});

test('no reply from the model: 8 in a row, or more than 20% of the last 50 turns, stops the run; a refused answer does not count', async () => {
  const { NoReplyGuard, isNoReply } = await import('../src/lean/community.ts');
  for (const m of ['Claude Code gave no reply: ', 'Claude Code gave no reply: Error: No messages returned from query', 'Claude Code gave no reply: SessionEnd hook [x] failed: Hook cancelled', 'the call timed out']) assert.ok(isNoReply(m), m);
  for (const m of ['upstream 500 after retries', "Claude Code: You've hit your weekly limit", 'Failed 3 of 40 hidden tests']) assert.ok(!isNoReply(m), m);
  // In a row: the 8th stops; a turn that came back (refused or not) starts the count again.
  const g = new NoReplyGuard();
  for (let k = 0; k < 7; k++) assert.equal(g.note(true), null);
  assert.equal(g.note(false), null);
  for (let k = 0; k < 7; k++) assert.equal(g.note(true), null);
  assert.match(g.note(true)!, /^no reply from the model: 8 model calls in a row/);
  // Scattered: 11 of the last 50 (more than 20%) stops; 10 of 50 does not.
  const at = (bad: number) => { const h = new NoReplyGuard(); let out: string | null = null; for (let k = 0; k < 50; k++) out = h.note(k % 4 === 0 && k / 4 < bad) ?? out; return out; };
  assert.equal(at(10), null);
  assert.match(at(11)!, /11 of the last 50 model calls/);
  // In a run: labs whose calls come back empty stop it after the 8th, with stopped.json and no more rounds.
  const { runCommunity } = await import('../src/lean/community.ts');
  const { mkdtempSync, readFileSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const root = mkdtempSync(join(tmpdir(), 'oso-noreply-'));
  let calls = 0;
  const empty = (async () => { calls++; throw new Error('Claude Code gave no reply: '); }) as never;
  const r = await runCommunity({ rules: 'shared', agents: ['a', 'b'], budget: 1, rounds: 40, repairs: 0, alpha: 1, mint: 0, effort: 'low', knowledge: 'off' }, () => empty, () => 0, 'test-noreply', () => {}, root);
  assert.match(r.stopped!, /8 model calls in a row/);
  assert.equal(calls, 8, 'stops at the end of the round of the 8th');
  assert.match(JSON.parse(readFileSync(join(root, 'test-noreply', 'stopped.json'), 'utf8')).reason, /no reply from the model/);
  // An ordinary error does not stop it.
  calls = 0;
  const boom = (async () => { calls++; throw new Error('upstream 500 after retries'); }) as never;
  const r2 = await runCommunity({ rules: 'shared', agents: ['a'], budget: 1, rounds: 12, repairs: 0, alpha: 1, mint: 0, effort: 'low', knowledge: 'off' }, () => boom, () => 0, 'test-noreply-500', () => {}, root);
  assert.equal(r2.stopped, undefined);
  assert.equal(calls, 12);
});

test('a turn that throws is kept in the log as an error, and not counted as a failed proof', async () => {
  const { runCommunity, stats } = await import('../src/lean/community.ts');
  const { mkdtempSync, readFileSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const root = mkdtempSync(join(tmpdir(), 'oso-err-'));
  const opts = { rules: 'shared' as const, agents: ['a'], budget: 1, rounds: 1, repairs: 0, alpha: 1, mint: 0, effort: 'low' as const, knowledge: 'off' as const };
  const boom = (() => { throw new Error('upstream 500 after retries'); }) as never;
  const r = await runCommunity(opts, () => boom, () => 0, 'err-test', () => {}, root);
  const logged = readFileSync(join(root, 'err-test', 'actions.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l));
  assert.equal(logged[0].kind, 'error');
  assert.match(logged[0].reason, /upstream 500/);
  assert.equal(stats(r).errors, 1);
  assert.equal(stats(r).failed, 0);
});

test("a lab's thinking is saved in its own file, not in the action log", async () => {
  const { runCommunity } = await import('../src/lean/community.ts');
  const { mkdtempSync, readFileSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const root = mkdtempSync(join(tmpdir(), 'oso-think-'));
  const chat = async () => ({ text: 'ACTION: pass', content: 'x', usage: { input: 1, output: 1, cacheRead: 0, cacheWrite: 0, cost: 0.001 }, stop: 'stop', reasoning: 'passing looks best' });
  const opts = { rules: 'shared' as const, agents: ['a'], budget: 1, rounds: 1, repairs: 0, alpha: 1, mint: 0, effort: 'low' as const, knowledge: 'off' as const, mayStop: false };
  await runCommunity(opts, () => chat as never, () => 0.001, 'think', () => {}, root);
  const saved = JSON.parse(readFileSync(join(root, 'think', 'reasoning.jsonl'), 'utf8'));
  assert.deepEqual([saved.action, saved.reasoning], [0, ['passing looks best']]);
  assert.doesNotMatch(readFileSync(join(root, 'think', 'actions.jsonl'), 'utf8'), /passing looks best/);
});

test('labs choosing what to publish: PUBLISH no keeps a lemma private until its target, and only a new result earns the proof-size reward', async () => {
  const { Community, proofSize, sizeReward, publishChoice } = await import('../src/lean/community.ts');
  assert.equal(proofSize('by\n  -- a comment\n  simp [foo]  /- block -/'), 5); // by simp [ foo ]
  assert.equal(sizeReward(82), 1.6);
  assert.equal(sizeReward(5000), 4);
  assert.equal(publishChoice(['Answer PUBLISH: yes or PUBLISH: no.', 'theorem x ...\nPUBLISH: no']), 'no');
  assert.equal(publishChoice(['PUBLISH: yes or PUBLISH: no']), undefined);
  const c = new Community({ rules: 'oso', alpha: 0.8, publishing: 'choose', knowledge: 'proof-size', agents: ['a', 'b'], budget: 1, rounds: 1, repairs: 0, mint: 1, effort: 'low' });
  const kept = { name: 'k1', ns: 'OSO', signature: '(n : Nat) : n + 0 = n', author: 0, public: false, round: 1, uses: [], size: 80, choice: 'no' as const };
  c.library.push(kept);
  assert.equal(c.visible(1).length, 0); // the other lab cannot see a kept lemma
  // Another lab publishes the same statement first: the kept one earns nothing when it is published later.
  const other = { ...kept, name: 'k2', author: 1, choice: 'yes' as const };
  c.library.push(other); c.publish(other, 1);
  assert.equal(c.earnings[1], 1.6); // 80 symbols → log2(3) = 1.6, kept whole (it used nothing)
  c.publish(kept, 2);
  assert.equal(c.earnings[0], 0);
  const p = c.systemPrompt(0);
  assert.match(p, /only PUBLISH: yes, or only PUBLISH: no/);
  assert.match(p, /keeps 80%/);
  assert.match(p, /up to 4, more for a longer proof/);
  // Another lab's target never publishes a lab's kept lemma; flow-back goes to the first publisher of a statement.
  const d = new Community({ rules: 'oso', alpha: 0.5, publishing: 'choose', knowledge: 'off', agents: ['a', 'b'], budget: 1, rounds: 1, repairs: 0, mint: 1, effort: 'low' });
  const k = { name: 'k', ns: 'OSO', signature: 'S', author: 0, public: false, round: 1, uses: [] };
  const pubA = { name: 'p', ns: 'OSO', signature: 'P', author: 0, public: false, round: 1, uses: ['OSO.k'] };
  const firstS = { name: 'f', ns: 'OSO', signature: 'S', author: 1, public: false, round: 1, uses: [] };
  d.library.push(k, pubA, firstS);
  d.publish(firstS, 1); d.publishBundle(pubA, 2);
  assert.equal(k.public, true); // its author's PUBLISH: yes on p took k along
  const t = { name: 't', ns: 'OSO', signature: 'T', author: 1, public: false, round: 3, uses: ['OSO.p'], target: 'C3' };
  d.library.push(t); d.publishBundle(t, 3);
  // C3's 4: b keeps 2, p gets 2 and keeps 1 (a); 1 flows to S, which b published first, not to a's copy k.
  assert.deepEqual(d.earnings, [1, 3]);
});

test('flow-back is split by the lines each cited result saves (its proof length), not by what it cost', async () => {
  const { Community } = await import('../src/lean/community.ts');
  const c = new Community({ rules: 'oso', alpha: 0.5, split: 'lines-saved', agents: ['a', 'b', 'c'], budget: 1, rounds: 1, repairs: 0, mint: 1, effort: 'low' });
  const long = { name: 'long', ns: 'OSO', signature: 'L', author: 0, public: true, round: 1, publishedRound: 1, uses: [], size: 300, cost: 0.01 };
  const short = { name: 'short', ns: 'OSO', signature: 'S', author: 1, public: true, round: 1, publishedRound: 1, uses: [], size: 100, cost: 0.09 };
  const t = { name: 't', ns: 'OSO', signature: 'T', author: 2, public: true, round: 2, publishedRound: 2, uses: ['OSO.long', 'OSO.short'] };
  c.library.push(long, short, t);
  c.pay(t, 8); // keeps 4; 4 flows back, 3 to the long proof and 1 to the short one, whatever they cost
  assert.deepEqual(c.earnings, [3, 1, 4]);
});

test('money follows earnings: each round the funder releases the same money, a share f of it by recent earnings', async () => {
  const { Community } = await import('../src/lean/community.ts');
  const c = new Community({ rules: 'oso', alpha: 0.8, follow: 0.5, agents: ['a', 'b'], budget: 1, rounds: 10, repairs: 0, mint: 1, effort: 'low' });
  c.fund(); // round 1: nobody has earned yet, so equal: 0.2 a round for both labs, 0.1 each
  assert.deepEqual(c.released, [0.1, 0.1]);
  const before = [...c.earnings];
  c.earnings[0] += 10; // lab 1 earns this round
  c.settle(before);
  c.fund(); // round 2: half equal (0.05 each), half by recent earnings (all to lab 1)
  assert.deepEqual(c.released.map((x) => Math.round(x * 1000) / 1000), [0.25, 0.15]);
  c.spent[1] = 0.16; // a turn can go a little over what it had
  assert.equal(c.active(1), false); // out of money this round
  assert.equal(c.done(), false); // more comes next round
  assert.match(c.systemPrompt(0), /Money: the funder releases the money round by round, \$0\.200 a round for all labs: 50% split equally/);
  // Without the setting, a fixed budget per lab, as before.
  const d = new Community({ rules: 'oso', alpha: 0.8, agents: ['a'], budget: 1, rounds: 10, repairs: 0, mint: 1, effort: 'low' });
  d.fund();
  assert.equal(d.budgetOf(0), 1);
  assert.doesNotMatch(d.systemPrompt(0), /Money:/);
});

test('labs that may not stop lose only the turn they pass', async () => {
  const { Community } = await import('../src/lean/community.ts');
  const base = { rules: 'shared' as const, agents: ['a', 'b'], budget: 1, rounds: 1, repairs: 0, alpha: 1, mint: 1, effort: 'low' as const, knowledge: 'off' as const };
  assert.match(new Community({ ...base, mayStop: false }).systemPrompt(0), /cannot stop early/);
  assert.match(new Community(base).systemPrompt(0), /ACTION: pass/);
  const { runCommunity } = await import('../src/lean/community.ts');
  const { mkdtempSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const passing = async () => ({ text: 'ACTION: pass', content: '', usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, stop: 'end_turn' });
  const r = await runCommunity({ ...base, rounds: 3, mayStop: false }, () => passing as never, () => 0.001, 'test-may-stop', () => {}, mkdtempSync(`${tmpdir()}/oso-stop-`));
  assert.equal(r.actions.filter((a) => a.kind === 'pass').length, 0);
  assert.equal(r.actions.length, 6, 'both labs take a turn in each of the 3 rounds');
});

test('labs choose with the knowledge reward off: the setups set it, whatever the common options say', async () => {
  const { Community, firstProofs } = await import('../src/lean/community.ts');
  const { societyOptions } = await import('../src/lean/societies.ts');
  const base = { rules: 'shared' as const, agents: ['a', 'b'], budget: 1, rounds: 1, repairs: 0, alpha: 1, mint: 1, effort: 'low' as const, knowledge: 'proof-size' as const };
  for (const [key, alpha] of [['choose-off-1', 1], ['choose-off-0.2', 0.2]] as const) {
    const o = societyOptions(key, base);
    assert.equal(o.knowledge, 'off');
    assert.equal(o.publishing, 'choose');
    assert.equal(o.alpha, alpha);
    assert.match(new Community(o).systemPrompt(0), /A new result earns nothing by itself/);
  }
  assert.equal(societyOptions('choose-1', { ...base, knowledge: 'off' }).knowledge, 'proof-size', 'the first labs-choose setups keep the reward');
  const e = (name: string, signature: string) => ({ name, signature, ns: 'OSO', author: 0, public: true, round: 1, uses: [] });
  assert.deepEqual(firstProofs([e('a', 'x :  1'), e('b', 'x : 1'), e('c', 'y')]).map((x) => x.name), ['a', 'c'], 'a repeat proof of a statement is left out');
});

test('a target pays its bounty once, even if a duplicate proof is published later', async () => {
  const { Community } = await import('../src/lean/community.ts');
  const com = new Community({ rules: 'shared', agents: ['a', 'b'], budget: 1, rounds: 1, repairs: 0, alpha: 1, mint: 0, effort: 'low', knowledge: 'off' });
  const t = com.targets[0];
  const entry = (author: number) => ({ name: com.uniqueName(`target_${t.publicId}`), ns: t.ns, signature: t.signature, author, target: t.publicId, public: false, round: 1, uses: [] });
  const first = entry(0); com.library.push(first); com.publish(first, 1);
  const dup = entry(1); com.library.push(dup); com.publish(dup, 2);
  assert.ok(com.earnings[0] > 0);
  assert.equal(com.earnings[1], 0);
});

test('lemma names never take a name the definitions use, and old runs read as the main set', async () => {
  const { Community } = await import('../src/lean/community.ts');
  const opts = { rules: 'shared' as const, agents: ['a'], budget: 1, rounds: 1, repairs: 0, alpha: 1, mint: 0, effort: 'low' as const, knowledge: 'off' as const };
  const big = new Community({ ...opts, problems: 'big' });
  assert.equal(big.uniqueName('tsort'), 'tsort_2');
  assert.equal(big.uniqueName('firstN'), 'firstN_2');
  assert.equal(big.targets.length, 27);
  assert.match(big.systemPrompt(1), /def tsort/);
  const old = new Community(opts);
  assert.equal(old.problems, 'main');
  assert.equal(old.targets.length, 8);
  assert.doesNotMatch(old.systemPrompt(1), /def tsort/);
});

test('every payout is in the ledger, the ledger adds up to the earnings, and flow-back hands out exactly what came in', async () => {
  const { Community, audit } = await import('../src/lean/community.ts');
  const d = new Community({ rules: 'oso', alpha: 0.5, publishing: 'choose', knowledge: 'off', agents: ['a', 'b'], budget: 1, rounds: 1, repairs: 0, mint: 1, effort: 'low' });
  const k = { name: 'k', ns: 'OSO', signature: 'S', author: 0, public: false, round: 1, uses: [] };
  const p = { name: 'p', ns: 'OSO', signature: 'P', author: 0, public: false, round: 1, uses: ['OSO.k'] };
  const t = { name: 't', ns: 'OSO', signature: 'T', author: 1, public: false, round: 3, uses: ['OSO.p'], target: 'C3' };
  d.library.push(k, p, t); d.publishBundle(p, 2); d.publishBundle(t, 3);
  // C3's bounty of 4: b keeps 2, p keeps 1, k gets 1; all three rows name the payout they came from.
  assert.deepEqual(d.ledger.map((x) => [x.lab, x.result, x.amount, x.why, x.from, x.value, x.round]), [[1, 't', 2, 'bounty', 't', 4, 3], [0, 'p', 1, 'bounty', 't', 4, 3], [0, 'k', 1, 'bounty', 't', 4, 3]]);
  const result = { opts: d.opts, actions: [], library: d.library, earnings: d.earnings, spent: [0, 0], ledger: d.ledger };
  assert.deepEqual(audit(result), { ok: true, problems: [], overspent: [0, 0] });
  // Books that do not balance are caught: earnings off the ledger, a payout that lost value, spending without an action.
  const bad = audit({ ...result, earnings: [2, 2], ledger: d.ledger.slice(0, 2), spent: [0.5, 0] });
  assert.equal(bad.ok, false);
  assert.ok(bad.problems.some((x) => /lab 1: ledger 1 but earnings 2/.test(x)));
  assert.ok(bad.problems.some((x) => /bounty from t: paid out 3 of 4/.test(x)));
  assert.ok(bad.problems.some((x) => /lab 1: actions cost 0 but spent 0.5/.test(x)));
  assert.deepEqual(bad.overspent, [0, 0]);
  // Money follows earnings: more released than the funder had is a problem; a lab past what it got is overspent.
  const f = audit({ ...result, opts: { ...d.opts, follow: 0.5 }, released: [1.5, 1], spent: [0, 0] });
  assert.ok(f.problems.some((x) => /released 2.5 of 2/.test(x)));
});

test('a run saves a manifest, why each reply ended, and its audit', async () => {
  const { runCommunity, stats } = await import('../src/lean/community.ts');
  const { MANIFEST_SCHEMA } = await import('../src/lean/manifest.ts');
  const { mkdtempSync, readFileSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const root = mkdtempSync(join(tmpdir(), 'oso-manifest-'));
  let n = 0;
  // One reply cut off by the length limit, then a pass that is not allowed (the turn is skipped).
  const chat = async () => (n++ % 2 ? { text: 'ACTION: pass', content: 'x', usage: { input: 1, output: 5, cacheRead: 0, cacheWrite: 0 }, stop: 'stop' } : { text: '', content: '', usage: { input: 1, output: 32000, cacheRead: 0, cacheWrite: 0 }, stop: 'length' });
  const opts = { rules: 'oso' as const, agents: ['m'], budget: 1, rounds: 1, repairs: 1, alpha: 0.2, mint: 0, effort: 'low' as const, knowledge: 'off' as const, mayStop: false };
  const r = await runCommunity(opts, () => chat as never, () => 0.01, 'man', () => {}, root);
  const m = JSON.parse(readFileSync(join(root, 'man', 'manifest.json'), 'utf8'));
  assert.equal(m.schema, MANIFEST_SCHEMA);
  assert.equal(m.runId, 'man');
  assert.match(m.code.commit, /^[0-9a-f]{40}$/);
  assert.equal(typeof m.code.dirty, 'boolean');
  assert.match(m.tools.lean, /lean4/);
  assert.match(m.problems.files['reference-dag.md'], /^[0-9a-f]{64}$/);
  assert.match(m.prompts, /^[0-9a-f]{64}$/);
  assert.deepEqual(m.models, ['m']);
  assert.deepEqual(r.actions[0].transcript.map((x) => [x.stop, x.output]), [['length', 32000], ['stop', 5]]);
  assert.deepEqual([stats(r).replies, stats(r).repliesCutOff], [2, 1]);
  assert.equal(r.audit?.ok, true);
  assert.deepEqual(JSON.parse(readFileSync(join(root, 'man', 'result.json'), 'utf8')).audit, r.audit);
});

test('bad settings are caught before a run spends anything', async () => {
  const { checkOptions } = await import('../src/lean/community.ts');
  const ok = { rules: 'oso' as const, agents: ['a', 'b'], budget: 1, rounds: 10, repairs: 2, alpha: 0.2, mint: 0, effort: 'low' as const };
  assert.deepEqual(checkOptions(ok), []);
  const bad = checkOptions({ ...ok, budget: NaN, rounds: 2.5, alpha: 1.2, follow: -1, effort: 'max' as never, problems: 'huge' as never, effortByLab: ['low'], only: ['Z-99'] });
  for (const x of [/budget/, /rounds/, /alpha/, /follow/, /effort must/, /problems must/, /effortByLab/, /Z-99/]) assert.ok(bad.some((b) => x.test(b)), String(x));
  assert.ok(checkOptions({ ...ok, rules: 'planner', agents: ['a'] }).some((b) => /planner needs/.test(b)));
});

test('told to prove: no bounty, reward or earnings in any prompt; earnings hidden: the rules stay, the numbers go', async () => {
  const { Community } = await import('../src/lean/community.ts');
  const { societyOptions } = await import('../src/lean/societies.ts');
  const base = { rules: 'oso' as const, agents: ['a', 'b'], budget: 1, rounds: 10, repairs: 0, alpha: 0.8, mint: 1, effort: 'low' as const, knowledge: 'off' as const };
  const prove = new Community(societyOptions('shared-prove', base));
  const text = prove.systemPrompt(0) + prove.turnPrompt(0, 1);
  assert.doesNotMatch(text, /earn|bount|reward/i);
  assert.match(text, /prove as many of the posted targets as it can/);
  assert.match(text, /published at once/);
  const hidden = new Community(societyOptions('oso-0.2-hidden', base));
  assert.match(hidden.systemPrompt(0), /keeps 20% and the rest flows back/);
  assert.match(hidden.systemPrompt(0), /Your aim is to earn/);
  assert.doesNotMatch(hidden.turnPrompt(0, 1), /earnings/i);
  assert.match(hidden.turnPrompt(0, 1), /bounty/);
  const shown = new Community(societyOptions('oso-0.2', base));
  assert.match(shown.turnPrompt(0, 1), /Your earnings so far/);
  // Apart from the earnings line, hidden and shown labs read the same prompts.
  assert.equal(hidden.systemPrompt(0), shown.systemPrompt(0));
  assert.equal(hidden.turnPrompt(0, 1), shown.turnPrompt(0, 1).replace(' Your earnings so far: 0.0.', ''));
});

test('charts: faint runs, dashes, a stopped line and the effect chart make valid SVG, and every label fits', async () => {
  const { lineChart, effectChart } = await import('../src/report/figures.ts');
  const svg = lineChart({ title: 't', subtitle: 's', xLabel: 'x', yLabel: 'y', x: [0, 2], y: [0, 2], xTicks: [0, 1, 2], yTicks: [0, 1, 2], markers: true,
    series: [{ name: 'A very long setup name, with its OSO parameters spelled out', slot: 3, colour: '#888', dash: '6 4', points: [[0, 0], [1, 1]], runs: [[[0, 0], [1, 2]], [[0, 0], [1, 0.5]]], stopped: 'not reached after 1' }] });
  // No element repeats an attribute (a repeated style made the whole SVG unreadable once).
  for (const tag of svg.match(/<[a-z]+ [^>]*>/g) ?? []) { const names = [...tag.matchAll(/\s([a-z-]+)="/g)].map((m) => m[1]); assert.equal(new Set(names).size, names.length, tag); }
  assert.match(svg, /stroke-dasharray="6 4"/);
  assert.equal((svg.match(/opacity:\.28/g) ?? []).length, 2);
  assert.match(svg, /not reached after 1/);
  // The canvas is wide enough for the end label.
  const width = Number(/viewBox="0 0 (\d+(?:\.\d+)?)/.exec(svg)![1]);
  assert.ok(width >= 64 + 506 + 6.9 * 'A very long setup name, with its OSO parameters spelled out: not reached after 1'.length);
  const eff = effectChart({ title: 'e', subtitle: 's', xLabel: 'd', rows: [{ label: 'Reward', detail: 'Changes: α 1 → α 0.2', est: 4.8, lo: 0.9, hi: 8.7 }] });
  assert.match(eff, /\+4\.8/);
  assert.match(eff, /\(\+0\.9 to \+8\.7\)/);
});

test('library search: rare words and name words rank first; nothing for no match', async () => {
  const { search } = await import('../src/lean/search.ts');
  const lib = [
    { name: 'add_zero_N', statement: '(n : N) : n + 0 = n' },
    { name: 'prod_mod_prime', statement: '(p : N) (hp : p.Prime) : prod p % p = p - 1' },
    { name: 'mul_comm_N', statement: '(a b : N) : a * b = b * a' },
    { name: 'wilsonStep', statement: '(p : N) : prod p % p = 1' },
  ];
  const t = (e: (typeof lib)[number]) => ({ name: e.name, statement: e.statement });
  assert.equal(search('prod mod prime', lib, t)[0].name, 'prod_mod_prime');
  assert.equal(search('wilson', lib, t)[0].name, 'wilsonStep');
  assert.deepEqual(search('gauss', lib, t), []);
});

test('free coordination: a search reply is paid by the harness, not the lab; without it the lab pays', async () => {
  const { runCommunity } = await import('../src/lean/community.ts');
  const { mkdtempSync, readFileSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const root = mkdtempSync(join(tmpdir(), 'oso-coord-'));
  const opts = { rules: 'shared' as const, agents: ['a'], budget: 1, rounds: 1, repairs: 0, alpha: 1, mint: 0, effort: 'low' as const, knowledge: 'off' as const, mayStop: false, librarySearch: 60 };
  // Each turn: one search, then a pass (not allowed, so the turn ends). Every reply costs $0.01.
  const script = () => { let k = 0; return (async () => ({ text: k++ === 0 ? 'ACTION: search add zero' : 'ACTION: pass', content: 'x', usage: { input: 1, output: 1, cacheRead: 0, cacheWrite: 0 }, stop: 'stop' })) as never; };
  const turn = async (run: string, free: boolean) => {
    await runCommunity({ ...opts, ...(free ? { freeCoordination: true } : {}) }, () => script(), () => 0.01, run, () => {}, root);
    return JSON.parse(readFileSync(join(root, run, 'actions.jsonl'), 'utf8').trim().split('\n')[0]);
  };
  const free = await turn('free', true), paid = await turn('paid', false);
  assert.equal(free.cost, 0.01); assert.equal(free.coordCost, 0.01); assert.equal(free.spentAfter, 0.01);
  assert.equal(paid.cost, 0.02); assert.equal(paid.coordCost, undefined);
  assert.equal(free.coordUsage.output, 1); assert.equal(free.usage.output, 2);
});

test('free coordination: thinking in a search reply is the lab\'s cost; only the search line is free', async () => {
  const { runCommunity, costOf, coordOf } = await import('../src/lean/community.ts');
  const { mkdtempSync, readFileSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const root = mkdtempSync(join(tmpdir(), 'oso-think-'));
  const opts = { rules: 'shared' as const, agents: ['a'], budget: 100, rounds: 1, repairs: 0, alpha: 1, mint: 0, effort: 'low' as const, knowledge: 'off' as const, mayStop: false, librarySearch: 60, freeCoordination: true };
  // One search reply that thinks for 500 output tokens after reading 1000, then a pass of 10 tokens. $1 a thousand tokens.
  const script = () => { let k = 0; return (async () => (k++ === 0 ? { text: 'ACTION: search add zero', content: 'x', usage: { input: 1000, output: 500, cacheRead: 0, cacheWrite: 0 }, stop: 'stop' }
    : { text: 'ACTION: pass', content: 'x', usage: { input: 0, output: 10, cacheRead: 0, cacheWrite: 0 }, stop: 'stop' })) as never; };
  const price = (_m: string, u: { input: number; output: number }) => (u.input + u.output) / 1000;
  const turn = async (run: string, extra: object) => {
    await runCommunity({ ...opts, ...extra }, () => script(), price, run, () => {}, root);
    return JSON.parse(readFileSync(join(root, run, 'actions.jsonl'), 'utf8').trim().split('\n')[0]);
  };
  const near = (a: number, b: number) => assert.ok(Math.abs(a - b) < 1e-9, `${a} is not ${b}`);
  // The search line (100 tokens) and the reading are free; the other 400 tokens of thinking and the pass are the lab's.
  const strict = await turn('strict', { freeSearchTokens: 100 });
  near(strict.cost, 0.41); near(strict.coordCost, 1.1); near(strict.spentAfter, 0.41);
  assert.deepEqual([strict.coordUsage.input, strict.coordUsage.output], [1000, 100]);
  near(costOf(strict) + coordOf(strict), 1.51);
  // Without the limit the whole search reply is free, as in qr-4 and before.
  const loose = await turn('loose', {});
  near(loose.cost, 0.01); near(loose.coordCost, 1.5);
  // Thinking that uses up the budget ends the turn: the search is still refunded, but no further reply is made.
  const over = await turn('over', { freeSearchTokens: 100, budget: 0.3 });
  near(over.cost, 0.4); near(over.coordCost, 1.1); assert.equal(over.reason, 'budget spent'); assert.equal(over.turns, 1);
  // Where budgets count the provider's charge, the thinking's share of that charge is the lab's (not its list price).
  const charged = (_m: string, u: { input: number; output: number; cost?: number }) => u.cost ?? (u.input + u.output) / 1000;
  let k = 0;
  const chat = (async () => (k++ === 0 ? { text: 'ACTION: search add zero', content: 'x', usage: { input: 1000, output: 500, cacheRead: 0, cacheWrite: 0, cost: 15 }, stop: 'stop' }
    : { text: 'ACTION: pass', content: 'x', usage: { input: 0, output: 10, cacheRead: 0, cacheWrite: 0, cost: 0.1 }, stop: 'stop' })) as never;
  await runCommunity({ ...opts, freeSearchTokens: 100 }, () => chat, charged, 'charged', () => {}, root);
  const ch = JSON.parse(readFileSync(join(root, 'charged', 'actions.jsonl'), 'utf8').trim().split('\n')[0]);
  near(ch.cost, 4.1); near(ch.coordCost, 11);
});

test('citable: a lab can cite its own results and what others have published, in the order it got them', async () => {
  const { citable } = await import('../src/lean/community.ts');
  const act = (agent: number, entry: string, more: object = {}) => ({ round: 1, agent, model: 'm', kind: 'lemma' as const, ok: true, turns: 1, spentAfter: 0, transcript: [], t: 0, usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, entry, ...more });
  const log = [act(0, 'a'), act(0, 'unused'), act(1, 'b'), act(0, 'target_M1', { kind: 'target', target: 'M1', uses: ['OSO.a'] }), act(1, 'target_M1_2', { kind: 'target', target: 'M1', reason: 'already solved by another lab: duplicate' }), act(2, 'failed', { ok: false })];
  const agents = ['m', 'm', 'm'];
  // Traditional: a proved target publishes its author's results it rests on; the rest stay private.
  assert.deepEqual(citable(log as never, { rules: 'traditional', agents }), [['a', 'unused', 'target_M1'], ['b', 'a', 'target_M1', 'target_M1_2'], ['a', 'target_M1']]);
  // Public at once: everyone gets everything, in order.
  assert.deepEqual(citable(log as never, { rules: 'shared', agents })[2], ['a', 'unused', 'b', 'target_M1', 'target_M1_2']);
  // Labs choose: a lemma with PUBLISH: yes is published, one without is kept.
  const chosen = [act(0, 'kept', { transcript: [{ text: 'ACTION: lemma\nPUBLISH: no' }] }), act(0, 'given', { transcript: [{ text: 'ACTION: lemma\nPUBLISH: yes' }] })];
  assert.deepEqual(citable(chosen as never, { rules: 'oso', publishing: 'choose', agents })[1], ['given']);
});

test('money: costOf is the labs\' work only, coordOf the searches, at the same price; old runs split by the charge', async () => {
  const { costOf, coordOf } = await import('../src/lean/community.ts');
  const { referenceCost } = await import('../src/lean/prices.ts');
  const m = 'deepseek/deepseek-v4.1-flash', u = (output: number) => ({ input: 1000, output, cacheRead: 0, cacheWrite: 0 });
  const base = { round: 1, agent: 0, model: m, kind: 'lemma' as const, ok: true, turns: 2, spentAfter: 0, transcript: [], t: 0 };
  const a = { ...base, usage: u(3000), cost: 0.002, coordCost: 0.001, coordUsage: u(1000) };
  const ref = (x: number) => referenceCost(m, u(x))!;
  // Work: the tokens less the search's (here the search read 1000 input tokens too).
  assert.ok(Math.abs(costOf(a) - referenceCost(m, { input: 0, output: 2000, cacheRead: 0 })!) < 1e-12);
  assert.ok(Math.abs(coordOf(a) - ref(1000)) < 1e-12);
  // Before coordUsage was kept: the charge's split.
  const old = { ...base, usage: u(3000), cost: 0.003, coordCost: 0.001 };
  assert.ok(Math.abs(costOf(old) + coordOf(old) - ref(3000)) < 1e-12);
  assert.ok(Math.abs(coordOf(old) - ref(3000) / 4) < 1e-12);
  // A turn lost to an error: no tokens, only charges.
  const err = { ...base, kind: 'error' as const, usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, cost: 0.002, coordCost: 0.001 };
  assert.equal(coordOf(err), 0.001);
  assert.equal(costOf(err), 0.002);
  assert.equal(costOf({ ...err, coordCost: undefined }), 0.002);
  assert.equal(costOf({ ...base, usage: u(3000), cost: 0.003 }), ref(3000));
});

test('shown library: half the newest, half related to the lab\'s last tries, in library order', async () => {
  const { Community } = await import('../src/lean/community.ts');
  const c = new Community({ rules: 'shared', agents: ['a', 'b'], budget: 1, rounds: 1, repairs: 0, alpha: 1, mint: 0, effort: 'low', knowledge: 'off', librarySearch: 4, relatedLemmas: true });
  const entry = (name: string, signature: string, round: number) => ({ name, ns: 'OSO', signature, author: 1, public: true, round, uses: [] });
  c.library.push(entry('wilson_prod', '(p : N) : prod p = p - 1', 1), entry('mul_comm_N', '(a b : N) : a * b = b * a', 2), entry('add_zero_N', '(n : N) : n + 0 = n', 3),
    entry('gauss_count', '(p : N) : count p = 0', 4), entry('newest_a', '(n : N) : n = n', 5), entry('newest_b', '(n : N) : n * 1 = n', 6));
  c.actions.push({ round: 6, agent: 0, model: 'a', kind: 'lemma', name: 'wilson_step', signature: '(p : N) : prod p % p = 1', ok: false, turns: 1, usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, spentAfter: 0, transcript: [], t: 0 });
  const shown = c.shownLibrary(0, c.visible(0), 4).map((e) => e.name);
  assert.deepEqual(shown.slice(-2), ['newest_a', 'newest_b']);
  assert.ok(shown.includes('wilson_prod'));
  assert.equal(shown.length, 4);
});

test('stuck note: a target that keeps failing is named in the prompt with the checker\'s last answer', async () => {
  const { Community } = await import('../src/lean/community.ts');
  const opts = { rules: 'shared' as const, agents: ['a', 'b'], budget: 1, rounds: 9, repairs: 0, alpha: 1, mint: 0, effort: 'low' as const, knowledge: 'off' as const, stuckNote: 3 };
  const com = new Community(opts);
  const id = com.targets[0].publicId;
  const fail = (agent: number, round: number) => com.actions.push({ round, agent, model: 'a', kind: 'target', target: id, ok: false, turns: 1, usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, spentAfter: 0, t: 0, transcript: [{ text: '', proof: ':= by simp', errors: [`unsolved goals\n⊢ step ${round}`] }] } as never);
  fail(0, 1); fail(1, 1);
  assert.doesNotMatch(com.turnPrompt(0, 2), /Stuck:/, 'two failures are not yet stuck');
  fail(0, 2);
  // Public at once: lab 2 sees the tries of both labs, and the last answer in full.
  assert.match(com.turnPrompt(1, 3), new RegExp(`Stuck:\\n${id} has been tried 3 times by the labs together and has failed every time\\. The last try ended with:\\n\`\`\`\\nunsolved goals\\n⊢ step 2`));
  // Private results: a lab counts only its own tries (lab 1 has two, lab 2 one).
  const alone = new Community({ ...opts, rules: 'traditional', stuckNote: 2 });
  alone.actions.push(...com.actions);
  assert.match(alone.turnPrompt(0, 3), /Stuck:/); assert.doesNotMatch(alone.turnPrompt(1, 3), /Stuck:/);
  // Unset: no note, as before.
  const off = new Community({ ...opts, stuckNote: undefined }); off.actions.push(...com.actions);
  assert.doesNotMatch(off.turnPrompt(0, 3), /Stuck:/);
});

test('round funding lets a started turn search and repair, then charges it before the next turn', async () => {
  const { Community } = await import('../src/lean/community.ts');
  const options = { rules: 'oso' as const, alpha: 0.2, agents: ['stub'], budget: 0.24, rounds: 60, repairs: 2,
    mint: 0, effort: 'low' as const, librarySearch: 10, freeCoordination: true, freeSearchTokens: 1 };
  const attempt = 'ACTION: target DOESNOTEXIST\n```lean\nby trivial\n```';
  for (const follow of [0.5, undefined]) {
    const c = new Community({ ...options, follow, budget: follow === undefined ? 0.004 : options.budget });
    c.fund();
    assert.equal(c.active(0), true);
    let calls = 0;
    const action = await c.act(0, 1, async () => ({
      text: calls++ === 0 ? 'ACTION: search add' : attempt,
      content: 'reply',
      stop: 'stop',
      usage: { input: 1, output: 4, cacheRead: 0, cacheWrite: 0 },
    }), (usage) => usage.output * 0.002, () => {});
    assert.equal(calls, follow === undefined ? 1 : 4);
    assert.equal(action.reason === 'budget spent', follow === undefined);
    assert.ok(Math.abs(c.spent[0] - (follow === undefined ? 0.006 : 0.030)) < 1e-9);
    assert.equal(action.coordCost, 0.002);
    assert.equal(c.active(0), false);
    if (follow !== undefined) {
      c.fund();
      assert.equal(c.active(0), false);
      for (let round = 3; round <= 8; round++) c.fund();
      assert.equal(c.active(0), true);
    }
  }
});

test('a usage limit or an empty account ends the run; other errors do not', async () => {
  const { stopsRun } = await import('../src/lean/community.ts');
  assert.match(stopsRun("Claude Code: You've hit your 5-hour limit · resets 1:30pm (America/Los_Angeles)")!, /^usage limit \(You've hit your 5-hour limit.*--continue/);
  assert.match(stopsRun("Claude Code: You've hit your weekly limit")!, /usage limit/);
  assert.equal(stopsRun('OpenRouter 402: Insufficient credits'), 'out of credit');
  // The Codex login's limit message mentions credits too: it is a usage limit, with the time it resets.
  assert.match(stopsRun('Codex CLI: r","message":"You’ve hit your usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 1:33 PM."}')!, /^usage limit \(You’ve hit your usage limit\..*1:33 PM.*--continue/);
  assert.equal(stopsRun('OpenRouter 500: upstream error'), null);
  assert.equal(stopsRun('the reply was cut off at the length limit'), null);
});

test('Codex labs: list price per model, cached tokens at the cached rate, and a price given for an unlisted model', async () => {
  const { codexPrice, CODEX_PRICES } = await import('../src/lean/agent.ts');
  const u = { input: 1_000_000, output: 100_000, cacheRead: 2_000_000, cacheWrite: 0 };
  assert.ok(Math.abs(codexPrice('codex:gpt-6.2-sol', u) - (2 + 0.2 + 1)) < 1e-9);
  assert.ok(Math.abs(codexPrice('codex:gpt-6-luna', u) - (0.1 + 0.02 + 0.05)) < 1e-9);
  assert.throws(() => codexPrice('codex:some-new-model', u), /--codex-price/);
  assert.ok(Math.abs(codexPrice('codex:some-new-model', u, [1, 0.5, 4]) - (1 + 1 + 0.4)) < 1e-9);
  for (const p of Object.values(CODEX_PRICES)) assert.ok(p.length === 3 && p[1] < p[0] && p[0] < p[2]);
});
