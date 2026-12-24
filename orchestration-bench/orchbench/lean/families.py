"""The kinds of single step a Lean task is made of. Every step says: for all n, $f n = $s n.
$f is computed one way, over $u; $s another way, over $v; $u and $v are equal by the steps before."""
from dataclasses import dataclass
from string import Template
from typing import Callable

Table = Callable[..., list[int]]        # (u or v at 0, 1, 2, ..., then the constants) -> values at 0, 1, 2, ...


@dataclass(frozen=True)
class Family:
    name: str
    hardness: int                       # 1 plain induction, 2 a stronger statement, 3 a different kind of statement
    ranges: tuple[tuple[int, int], ...]  # where the constants $c and $d are drawn from
    impl: str                           # Lean definitions; $f, $s, $g, ... stand for the names drawn for the step
    spec: str
    proof: str                          # of the step, given `uv : ∀ n, T.$u n = T.$v n`
    impl_table: Table                   # the same definitions in Python, for testing by number
    spec_table: Table


def fill(text: str, names: dict[str, str], params: list[int]) -> str:
    return Template(text).substitute(names, **dict(zip("cd", map(str, params))))


def _scan(step, start, u, read=lambda x: x):
    """read(x0), read(x1), ... where x0 = start and x(n+1) = step(x(n), u[n], n)."""
    out, x = [], start
    for n, un in enumerate(u):
        out.append(read(x))
        x = step(x, un, n)
    return out


def _acc(u, c):
    out = []
    for n in range(len(u)):
        a = c
        for i in reversed(range(n)):
            a += u[i]
        out.append(a)
    return out


def _pair_spec(v, c, d):
    out = [c, d]
    for vn in v:
        out.append(out[-1] + out[-2] + vn)
    return out[:len(v)]


def _flip(u, c, d):
    out = []
    for n in range(len(u)):
        a, b = c, d
        for i in reversed(range(n)):
            a, b = b + u[i], a + 2 * u[i]
        out.append(a)
    return out


def _flip_spec(v, c, d):
    h = _scan(lambda x, vn, n: x + (2 * vn if n % 2 else vn), 0, v)
    return [x + (d if n % 2 else c) for n, x in enumerate(h)]


def _rev(u, c):
    return [c + sum(u[n - 1 - j] for j in range(n)) for n in range(len(u))]


def _horner(u, c, d):
    out = []
    for n in range(len(u)):
        x = c
        for i in reversed(range(n)):
            x = d * x + u[i]
        out.append(x)
    return out


def _horner_spec(v, c, d):
    return [c * d ** n + x for n, x in enumerate(_scan(lambda x, vn, n: x + d ** n * vn, 0, v))]


def _double_spec(v, c, d):
    return [c + sum(d + (n - j) * v[j] for j in range(n)) for n in range(len(v))]


FAMILIES = [
    Family("step", 1, ((2, 9), (2, 9)),
           impl="""\
def $f : Nat → Int
  | 0 => $c
  | n+1 => 2 * $f n + ($u n + $d)""",
           spec="""\
def $s : Nat → Int
  | 0 => $c
  | n+1 => $d + $s n + $v n + $s n""",
           proof="""\
  intro n; induction n with
  | zero => rfl
  | succ n ih => simp only [T.$f, T.$s, ih, uv]; omega""",
           impl_table=lambda u, c, d: _scan(lambda x, un, n: 2 * x + (un + d), c, u),
           spec_table=lambda v, c, d: _scan(lambda x, vn, n: d + x + vn + x, c, v)),

    Family("acc", 2, ((2, 9),),
           impl="""\
def $g : Nat → Int → Int
  | 0, a => a
  | n+1, a => $g n (a + $u n)
def $f (n : Nat) : Int := $g n $c""",
           spec="""\
def $s : Nat → Int
  | 0 => $c
  | n+1 => $v n + $s n""",
           proof="""\
  have aux : ∀ n a, T.$g n a = T.$s n - $c + a := by
    intro n; induction n with
    | zero => intro a; simp only [T.$g, T.$s]; omega
    | succ n ih => intro a; simp only [T.$g, T.$s, ih, uv]; omega
  intro n; simp only [T.$f, aux]; omega""",
           impl_table=_acc,
           spec_table=lambda v, c: _scan(lambda x, vn, n: vn + x, c, v)),

    Family("pair", 2, ((2, 9), (2, 9)),
           impl="""\
def $g : Nat → Int × Int
  | 0 => ($c, $d)
  | n+1 => (($g n).2, ($g n).1 + ($g n).2 + $u n)
def $f (n : Nat) : Int := ($g n).1""",
           spec="""\
def $s : Nat → Int
  | 0 => $c
  | 1 => $d
  | n+2 => $s (n+1) + $s n + $v n""",
           proof="""\
  have aux : ∀ n, T.$g n = (T.$s n, T.$s (n+1)) := by
    intro n; induction n with
    | zero => rfl
    | succ n ih => simp only [T.$g, T.$s, ih, uv]; congr 1; omega
  intro n; simp only [T.$f, aux]""",
           impl_table=lambda u, c, d: _scan(lambda x, un, n: (x[1], x[0] + x[1] + un), (c, d), u, lambda x: x[0]),
           spec_table=_pair_spec),

    Family("flip", 2, ((2, 9), (11, 19)),
           impl="""\
def $g : Nat → Int → Int → Int
  | 0, a, _ => a
  | n+1, a, b => $g n (b + $u n) (a + 2 * $u n)
def $f (n : Nat) : Int := $g n $c $d""",
           spec="""\
def $h : Nat → Int
  | 0 => 0
  | n+1 => $h n + if n % 2 = 0 then $v n else 2 * $v n
def $s (n : Nat) : Int := $h n + if n % 2 = 0 then $c else $d""",
           proof="""\
  have aux : ∀ n a b, T.$g n a b = T.$h n + if n % 2 = 0 then a else b := by
    intro n; induction n with
    | zero => intro a b; simp [T.$g, T.$h]
    | succ n ih => intro a b; simp only [T.$g, T.$h, ih, uv]; omega
  intro n; simp only [T.$f, T.$s, aux]""",
           impl_table=_flip,
           spec_table=_flip_spec),

    Family("rev", 3, ((2, 9),),
           impl="""\
def $g : Nat → Nat → Int
  | _, 0 => $c
  | m, j+1 => $g m j + $u (m - 1 - j)
def $f (n : Nat) : Int := $g n n""",
           spec="""\
def $s : Nat → Int
  | 0 => $c
  | n+1 => $s n + $v n""",
           proof="""\
  have aux : ∀ m j, j ≤ m → T.$g m j = T.$s m - T.$s (m - j) + $c := by
    intro m j; induction j with
    | zero => intro _; simp only [T.$g, Nat.sub_zero]; omega
    | succ j ih =>
      intro h
      have e : m - j = (m - 1 - j) + 1 := by omega
      have e' : m - (j + 1) = m - 1 - j := by omega
      simp only [T.$g, ih (by omega), uv, e, e', T.$s]; omega
  intro n; simp only [T.$f, aux n n (Nat.le_refl n), Nat.sub_self, T.$s]; omega""",
           impl_table=_rev,
           spec_table=lambda v, c: _scan(lambda x, vn, n: x + vn, c, v)),

    Family("horner", 3, ((2, 9), (2, 3)),
           impl="""\
def $g : Nat → Int → Int
  | 0, x => x
  | n+1, x => $g n ($d * x + $u n)
def $f (n : Nat) : Int := $g n $c""",
           spec="""\
def $p : Nat → Int
  | 0 => 1
  | n+1 => $d * $p n
def $h : Nat → Int
  | 0 => 0
  | n+1 => $h n + $p n * $v n
def $s (n : Nat) : Int := $c * $p n + $h n""",
           proof="""\
  have aux : ∀ n x, T.$g n x = x * T.$p n + T.$h n := by
    intro n; induction n with
    | zero => intro x; simp only [T.$g, T.$p, T.$h]; omega
    | succ n ih => intro x; simp only [T.$g, T.$p, T.$h, ih, uv]; grind
  intro n; simp only [T.$f, T.$s, aux]""",
           impl_table=_horner,
           spec_table=_horner_spec),

    Family("double", 3, ((2, 9), (2, 9)),
           impl="""\
def $g : Nat → Int × Int
  | 0 => ($c, $d)
  | n+1 => (($g n).1 + ($g n).2 + $u n, ($g n).2 + $u n)
def $f (n : Nat) : Int := ($g n).1""",
           spec="""\
def $h : Nat → Nat → Int
  | _, 0 => $c
  | m, j+1 => $h m j + $d + ((m : Int) - j) * $v j
def $s (n : Nat) : Int := $h n n""",
           proof="""\
  have shift : ∀ m j, T.$h (m+1) j = T.$h m j + (T.$g j).2 - $d := by
    intro m j; induction j with
    | zero => simp only [T.$h, T.$g]; omega
    | succ j ih => simp only [T.$h, T.$g, ih, uv]; grind
  intro n; induction n with
  | zero => rfl
  | succ n ih =>
    simp only [T.$f, T.$s] at ih
    simp only [T.$f, T.$s, T.$g, T.$h, shift, ← ih, uv]; grind""",
           impl_table=lambda u, c, d: _scan(lambda x, un, n: (x[0] + x[1] + un, x[1] + un), (c, d), u, lambda x: x[0]),
           spec_table=_double_spec),
]
