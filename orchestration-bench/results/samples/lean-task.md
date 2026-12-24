# A sample Lean task: 3 steps, tight

`lean-tight-003-0000`, made by our generator. "Tight" means each step builds on the ones before it.

## What an agent sees (steps hidden, as on the main ladder)

~~~text
TASK b22a6f3e

Prove this theorem about the definitions below, in a piece named `target`:
theorem target : ∀ n, T.f3 n = T.s2 n

Reply with pieces of Lean 4 (core library only: no Mathlib, no `import`). A piece called NAME must prove a
`theorem NAME`; it may hold other definitions and lemmas too. NAME starts with a small letter and has only letters,
digits and `_`, at most 100. A piece may use the theorem of any other piece by its name, but not in a circle.
The definitions are in the namespace `T`: write `T.` before their names.
`sorry`, new axioms and `native_decide` are refused.

Definitions:
namespace T

def u1 (n : Nat) : Int := 4 * n + 2

def g1 : Nat → Int × Int
  | 0 => (2, 6)
  | n+1 => ((g1 n).2, (g1 n).1 + (g1 n).2 + u1 n)

def f1 (n : Nat) : Int := (g1 n).1

def u2 (n : Nat) : Int := 1 * f1 n + 5 * n + 5

def v1 (n : Nat) : Int := 4 * n + 2

def g3 : Nat → Int × Int
  | 0 => (3, 4)
  | n+1 => ((g3 n).2, (g3 n).1 + (g3 n).2 + u2 n)

def f2 (n : Nat) : Int := (g3 n).1

def u3 (n : Nat) : Int := 3 * f1 n + 2 * f2 n + 2 * n + 4

def s1 : Nat → Int
  | 0 => 2
  | 1 => 6
  | n+2 => s1 (n+1) + s1 n + v1 n

def g2 : Nat → Int × Int
  | 0 => (8, 3)
  | n+1 => ((g2 n).2, (g2 n).1 + (g2 n).2 + u3 n)

def f3 (n : Nat) : Int := (g2 n).1

def v2 (n : Nat) : Int := 1 * s1 n + 5 * n + 5

def s3 : Nat → Int
  | 0 => 3
  | 1 => 4
  | n+2 => s3 (n+1) + s3 n + v2 n

def v3 (n : Nat) : Int := 3 * s1 n + 2 * s3 n + 2 * n + 4

def s2 : Nat → Int
  | 0 => 8
  | 1 => 3
  | n+2 => s2 (n+1) + s2 n + v3 n

def Target : Prop := ∀ n, T.f3 n = T.s2 n

end T


=== goal target ===
∀ n, T.f3 n = T.s2 n
=== end ===

ASK solve. Reply with one block per piece you add or replace: a line `=== piece NAME ===`, the text, a line `=== end ===`. The final result must be in the piece named `target`.
~~~

## Our own steps and solution (never shown to an agent)

### n01

`∀ n, T.f1 n = T.s1 n`

~~~lean
theorem uv : ∀ n, T.u1 n = T.v1 n := by
  intro n; simp only [T.u1, T.v1]
theorem n01 : ∀ n, T.f1 n = T.s1 n := by
  have aux : ∀ n, T.g1 n = (T.s1 n, T.s1 (n+1)) := by
    intro n; induction n with
    | zero => rfl
    | succ n ih => simp only [T.g1, T.s1, ih, uv]; congr 1; omega
  intro n; simp only [T.f1, aux]
~~~

### n02, builds on n01

`∀ n, T.f2 n = T.s3 n`

~~~lean
theorem uv : ∀ n, T.u2 n = T.v2 n := by
  intro n; simp only [T.u2, T.v2, n01]
theorem n02 : ∀ n, T.f2 n = T.s3 n := by
  have aux : ∀ n, T.g3 n = (T.s3 n, T.s3 (n+1)) := by
    intro n; induction n with
    | zero => rfl
    | succ n ih => simp only [T.g3, T.s3, ih, uv]; congr 1; omega
  intro n; simp only [T.f2, aux]
~~~

### target, builds on n01, n02

`∀ n, T.f3 n = T.s2 n`

~~~lean
theorem uv : ∀ n, T.u3 n = T.v3 n := by
  intro n; simp only [T.u3, T.v3, n01, n02]
theorem target : ∀ n, T.f3 n = T.s2 n := by
  have aux : ∀ n, T.g2 n = (T.s2 n, T.s2 (n+1)) := by
    intro n; induction n with
    | zero => rfl
    | succ n ih => simp only [T.g2, T.s2, ih, uv]; congr 1; omega
  intro n; simp only [T.f3, aux]
~~~

## How it is checked

- Our solution: final check says **ok**; the target rests on 3 of 3 pieces.
- 12 broken versions were made with the task, and all of them must fail. One of them (`wrong-constant` in n02), put in place of our own n02: final check says **error**.
- The agent, checking before it hands in, would be told:

~~~text
n02:
line 1: unsolved goals
n : Nat
⊢ 1 * T.s1 n + 5 * ↑n + 5 = 1 * T.s1 n + 5 * ↑n + 5 + 1
line 7: omega could not prove the goal:
No usable constraints found. You may need to unfold definitions so `omega` can see linear arithmetic facts about `Nat` and `Int`, which may also involve multiplication, division, and modular remainder by constants.
~~~

The broken piece:

~~~lean
theorem uv : ∀ n, T.u2 n = T.v2 n + 1 := by
  intro n; simp only [T.u2, T.v2, n01]
theorem n02 : ∀ n, T.f2 n = T.s3 n := by
  have aux : ∀ n, T.g3 n = (T.s3 n, T.s3 (n+1)) := by
    intro n; induction n with
    | zero => rfl
    | succ n ih => simp only [T.g3, T.s3, ih, uv]; congr 1; omega
  intro n; simp only [T.f2, aux]
~~~
