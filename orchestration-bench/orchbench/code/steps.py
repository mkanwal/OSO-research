"""The rules a coding task is made of, and how one module is put together from them.

Each rule turns a series (a list of integers from 0 to 1008) into a new one. Orderings compare remainders,
so that ties are common and "larger" and "at least as large" really differ."""
import random
import re
from collections.abc import Callable
from dataclasses import dataclass, replace

KEEP, MOD = 32, 1009                    # after every rule: the first 32 values, each modulo 1009
CUT = f"x = [v % {MOD} for v in x[:{KEEP}]]"            # that, in the reference
NO_CAP, NO_MODULO = f"x = [v % {MOD} for v in x]", f"x = x[:{KEEP}]"


@dataclass(frozen=True)
class Step:
    name: str
    draw: Callable[[random.Random], tuple]         # parameters
    english: Callable[..., str]                    # the rule in plain words, as an order about "the series"
    source: Callable[..., str]                     # reference code lines, x -> x
    slow: Callable[..., list]                      # second implementation, straight from the definition
    bumps: Callable[[tuple], list[tuple]]          # parameter changes that alter the meaning


def _small(rng):
    return rng.randint(3, 6)                       # divides values into few classes, so ties are common


def _times(rng):
    return rng.randint(2, 30)


def _compare(rng):                                 # parameters of the four rules that compare remainders
    return _small(rng), _times(rng), rng.randint(0, 1)


def _bump_compare(p):
    m, k, flag = p
    return [(m + 1, k, flag), (m, k + 1, flag), (m, k, 1 - flag)]


# ---- second implementations: the definition, word for word ------------------------------------

def _slow_reset(x, m, r, s):
    out = []
    for i in range(len(x)):
        ends = [j for j in range(i) if x[j] % m == r]
        out.append(s + sum(x[ends[-1] + 1:i + 1]) if ends else sum(x[:i + 1]))
    return out


def _slow_order(x, m, sign):
    left, out = list(x), []
    while left:
        low = min(v % m for v in left)
        best = [v for v in left if v % m == low]
        out.append(max(best) if sign < 0 else min(best))
        left.remove(out[-1])
    return out


def _slow_window(x, w, k):
    return [v + k * sorted(x[j] for j in range(i + 1) if i - j < w)[-1] for i, v in enumerate(x)]


def _slow_rising(x, m, k, equal):
    def rises(run):
        return all(b % m > a % m or (equal and b % m == a % m) for a, b in zip(run, run[1:]))
    return [x[i] + k * max(n for n in range(1, i + 2) if rises(x[i + 1 - n:i + 1])) for i in range(len(x))]


def _slow_back(x, m, k, equal):
    return [v + k * min([i - j for j in range(i) if x[j] % m - v % m >= 1 - equal], default=0)
            for i, v in enumerate(x)]


def _slow_earlier(x, m, k, equal):
    seen, out = [0] * m, []
    for v in x:
        out.append(v + k * sum(seen[v % m + 1 - equal:]))
        seen[v % m] += 1
    return out


def _slow_groups(x, m, k):
    starts = [i for i in range(len(x)) if i == 0 or x[i] % m != x[i - 1] % m]
    return [n for a, b in zip(starts, [*starts[1:], len(x)]) for n in (sum(x[a:b]), k * (b - a))]


def _slow_distinct(x, m, last):
    kept = {}
    for i, v in enumerate(x):
        if last or v % m not in kept:
            kept[v % m] = i
    return [x[i] for i in sorted(kept.values())]


def _slow_rank(x, m, k, later):
    order = sorted((v % m, -i if later else i) for i, v in enumerate(x))
    return [v + k * (1 + order.index((v % m, -i if later else i))) for i, v in enumerate(x)]


def _slow_block(x, c, k):
    return [v + k * max(sum(u - c for u in x[j:i + 1]) for j in range(i + 1)) for i, v in enumerate(x)]


STEPS: dict[str, Step] = {s.name: s for s in [
    Step("reset",
         lambda rng: (rng.randint(2, 4), rng.randint(0, 1), rng.randint(1, 30)),
         lambda m, r, s: f"replace each value by a running total that starts at 0 and has just had that value added; "
                         f"whenever a value leaves remainder {r} when divided by {m}, set the total to {s} "
                         f"after writing it down",
         lambda m, r, s: f"y, total = [], 0\nfor v in x:\n    total += v\n    y.append(total)\n"
                         f"    if v % {m} == {r}:\n        total = {s}\nx = y",
         _slow_reset,
         lambda p: [(p[0] + 1, p[1], p[2]), (p[0], 1 - p[1], p[2]), (p[0], p[1], p[2] + 1)]),
    Step("order",
         lambda rng: (_small(rng), rng.choice((-1, 1))),
         lambda m, sign: f"sort the values by their remainder when divided by {m}, smallest remainder first; among "
                         f"equal remainders the {'larger' if sign < 0 else 'smaller'} value comes first",
         lambda m, sign: f"x = sorted(x, key=lambda v: (v % {m}, {'-v' if sign < 0 else 'v'}))",
         _slow_order,
         lambda p: [(p[0] + 1, p[1]), (p[0], -p[1])]),
    Step("window",
         lambda rng: (rng.randint(2, 3), _times(rng)),
         lambda w, k: f"add to each value {k} times the largest of the last {w} values up to and including it "
                      f"(fewer near the start)",
         lambda w, k: f"x = [v + {k} * max(x[max(0, i - {w - 1}):i + 1]) for i, v in enumerate(x)]",
         _slow_window,
         lambda p: [(p[0] + 1, p[1]), (p[0], p[1] + 1)]),
    Step("rising",
         _compare,
         lambda m, k, equal: f"add to each value {k} times the length of the longest run of neighbours that ends with "
                             f"it and in which the remainder when divided by {m} "
                             + ("never falls" if equal else "rises at every step") + " (the value alone has length 1)",
         lambda m, k, equal: f"y, run = [], 0\nfor i, v in enumerate(x):\n"
                             f"    run = run + 1 if i and x[i - 1] % {m} {'<=' if equal else '<'} v % {m} else 1\n"
                             f"    y.append(v + {k} * run)\nx = y",
         _slow_rising, _bump_compare),
    Step("back",
         _compare,
         lambda m, k, equal: f"add to each value {k} times the number of places back to the nearest earlier value "
                             f"whose remainder when divided by {m} is {'at least as large' if equal else 'larger'} "
                             f"(1 for the value just before; 0 if there is none)",
         lambda m, k, equal: f"x = [v + {k} * next((i - j for j in range(i - 1, -1, -1) "
                             f"if x[j] % {m} {'>=' if equal else '>'} v % {m}), 0)\n     for i, v in enumerate(x)]",
         _slow_back, _bump_compare),
    Step("earlier",
         _compare,
         lambda m, k, equal: f"add to each value {k} times the number of earlier values whose remainder when divided "
                             f"by {m} is {'at least as large' if equal else 'larger'}",
         lambda m, k, equal: f"x = [v + {k} * sum(u % {m} {'>=' if equal else '>'} v % {m} for u in x[:i]) "
                             f"for i, v in enumerate(x)]",
         _slow_earlier, _bump_compare),
    Step("groups",
         lambda rng: (rng.randint(2, 3), _times(rng)),
         lambda m, k: f"cut the series into runs of neighbours, as long as possible, that share the same remainder "
                      f"when divided by {m}; replace each run by two values: its sum, then {k} times its length",
         lambda m, k: f"y = []\nfor i, v in enumerate(x):\n    if i and x[i - 1] % {m} == v % {m}:\n"
                      f"        y[-2] += v\n        y[-1] += {k}\n    else:\n        y += [v, {k}]\nx = y",
         _slow_groups,
         lambda p: [(p[0] + 1, p[1]), (p[0], p[1] + 1)]),
    Step("distinct",
         lambda rng: (rng.randint(5, 9), rng.randint(0, 1)),
         lambda m, last: f"drop every value for which some {'later' if last else 'earlier'} value leaves the same "
                         f"remainder when divided by {m}",
         lambda m, last: f"x = [v for i, v in enumerate(x) "
                         f"if v % {m} not in [u % {m} for u in {'x[i + 1:]' if last else 'x[:i]'}]]",
         _slow_distinct,
         lambda p: [(p[0] + 1, p[1]), (p[0], 1 - p[1])]),
    Step("rank",
         _compare,
         lambda m, k, later: f"add to each value {k} times its place, counted from 1, when the values are ordered by "
                             f"remainder when divided by {m}, smallest first; among equal remainders the one that "
                             f"stands {'later' if later else 'earlier'} in the series comes first",
         lambda m, k, later: f"x = [v + {k} * (1 + sum(u % {m} < v % {m} or (u % {m} == v % {m} and j "
                             f"{'>' if later else '<'} i)\n     for j, u in enumerate(x))) for i, v in enumerate(x)]",
         _slow_rank, _bump_compare),
    Step("block",
         lambda rng: (rng.randint(300, 700), _times(rng)),
         lambda c, k: f"add to each value {k} times the largest sum of a run of one or more neighbours that ends with "
                      f"it, where {c} is first taken off every value in the run",
         lambda c, k: f"y, best = [], 0\nfor v in x:\n    best = max(best, 0) + v - {c}\n"
                      f"    y.append(v + {k} * best)\nx = y",
         _slow_block,
         lambda p: [(p[0] + 1, p[1]), (p[0], p[1] + 1)]),
]}


# ---- one module ------------------------------------------------------------------------------

@dataclass(frozen=True)
class Part:
    """What one module does: add up `terms` position by position, add `plus`, then apply `rules`."""
    terms: tuple[tuple[str, int], ...]             # (a dependency, or "xs" in a module without any; its weight)
    plus: int
    rules: tuple[tuple[str, tuple], ...]           # (name in STEPS, parameters)


def draw_part(deps: list[str], hardness: int, rng: random.Random) -> Part:
    rules = rng.sample(list(STEPS), hardness)      # never the same rule twice, so their order matters
    return Part(tuple((d, rng.randint(2, 30)) for d in deps or ["xs"]), rng.randint(1, 99),
                tuple((r, STEPS[r].draw(rng)) for r in rules))


def sum_english(terms: list[tuple[str, int]], plus: int) -> str:
    """The first rule of every module, with the terms' names as the reader knows them."""
    if len(terms) == 1:
        return f"multiply every value of {terms[0][0]} by {terms[0][1]}, then add {plus}"
    listed = " plus ".join(f"{w} times the one in {name}" for name, w in terms)
    return (f"add up the values at the same position: {listed}, plus {plus}; the result is as long as the longest of "
            f"them, and a missing value counts as 0")


def source(name: str, part: Part) -> str:
    calls = ["xs" if t == "xs" else f"{t}(xs)" for t, _ in part.terms]
    total = " + ".join(f"{w} * p[{i}]" for i, (_, w) in enumerate(part.terms))
    body = [f"x = [{total} + {part.plus} for p in zip_longest({', '.join(calls)}, fillvalue=0)]", CUT]
    for rule, params in part.rules:
        body += [*STEPS[rule].source(*params).split("\n"), CUT]
    uses = [f"from {t} import {t}" for t, _ in part.terms if t != "xs"]
    return "\n".join(["from itertools import zip_longest", *uses, "", "", f"def {name}(xs):",
                      *(f"    {line}" for line in [*body, "return tuple(x)"]), ""])


def slow(part: Part, series: dict[str, tuple]) -> tuple:
    """The module's result from its definition, without the reference text. `series`: "xs" and the dependencies."""
    def cut(x):
        return [v % MOD for v in x][:KEEP]
    rows = [(series[t], w) for t, w in part.terms]
    x = cut([part.plus + sum(w * s[i] for s, w in rows if i < len(s)) for i in range(max(len(s) for s, _ in rows))])
    for rule, params in part.rules:
        x = cut(STEPS[rule].slow(x, *params))
    return tuple(x)


def variants(part: Part, others: list[str]) -> list[tuple[str, Part]]:
    """Every broken version of a module, as (what was done, module). `others`: modules it could wrongly use."""
    out = []
    for i, (rule, params) in enumerate(part.rules):
        def with_rule(*new):
            return replace(part, rules=part.rules[:i] + new + part.rules[i + 1:])
        out.append(("drop-rule", with_rule()))
        out += [("bump-rule", with_rule((rule, p))) for p in STEPS[rule].bumps(params)]
    for i in range(len(part.rules) - 1):
        a, b = part.rules[i:i + 2]
        out.append(("swap-rules", replace(part, rules=part.rules[:i] + (b, a) + part.rules[i + 2:])))
    out.append(("bump-sum", replace(part, plus=part.plus + 1)))
    for i, (dep, w) in enumerate(part.terms):
        before, after = part.terms[:i], part.terms[i + 1:]
        out.append(("bump-sum", replace(part, terms=(*before, (dep, w + 1), *after))))
        if dep != "xs":
            out.append(("drop-dep", replace(part, terms=before + after or (("xs", w),))))
            other = others[i % len(others)] if others else "xs"
            out.append(("swap-dep", replace(part, terms=(*before, (other, w), *after))))
    return out


# ---- slips: small things a good answer may forget, that rarely show ------------------------------

def forget(text: str, instead: str, places) -> str:
    """The module with `instead` for some of its cuts, counted from 0."""
    parts = text.split(CUT)
    return "".join(p + (instead if i in places else CUT) for i, p in enumerate(parts[:-1])) + parts[-1]


def plain_zip(text: str) -> str:
    return re.sub(r"zip_longest\((.*), fillvalue=0\)", r"zip(\1)", text)


def slips(name: str, text: str) -> dict[str, str]:
    """Text -> what was forgotten in it. Not the last cut of a module that others use: they add it up and cut again,
    so that the answer stays right."""
    cuts = range(text.count(CUT) - (name != "target"))
    found = {forget(text, NO_CAP, cuts): "drop-cap", plain_zip(text): "plain-zip"}
    for i in cuts:
        found |= {forget(text, NO_CAP, [i]): "drop-cap", forget(text, NO_MODULO, [i]): "drop-modulo"}
    found.pop(text, None)                          # with one dependency, both kinds of zip are the same
    return found


def careless(reference: dict[str, str]) -> dict[str, dict[str, str]]:
    """What was forgotten -> the whole answer, with the same slip in every module."""
    def everywhere(change):
        return {n: change(text) for n, text in reference.items()}

    def but_last(text):
        return range(text.count(CUT) - 1)
    return {"no cap": everywhere(lambda t: t.replace(CUT, NO_CAP)),
            "cap once per module": everywhere(lambda t: forget(t, NO_CAP, but_last(t))),
            "modulo once per module": everywhere(lambda t: forget(t, NO_MODULO, but_last(t))),
            "both once per module": everywhere(lambda t: forget(t, "x = list(x)", but_last(t))),
            "plain zip": everywhere(plain_zip)}
