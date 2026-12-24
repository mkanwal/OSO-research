"""Coding tasks: made from a graph and a few rules, checked by running the answer in the box."""
import json
import random
import sys
from collections import Counter
from pathlib import Path

from orchbench.box import BoxError, Limits, run_box
from orchbench.code.runner import Program
from orchbench.code.steps import KEEP, MOD, Part, STEPS, draw_part, slow, source, sum_english, variants
from orchbench.graph import build_graph
from orchbench.prompts import NAME
from orchbench.types import WHOLE, Broken, Check, Goal, HarnessFault, Knobs, Node, Task, View

RUNNER = Path(__file__).with_name("runner.py").read_bytes()
LIMITS = Limits(10, 10, 512, 8, 2)
HIDDEN, MORE = 40, 20                    # hidden inputs; extra ones when a broken version survives
REDRAWS = 50                             # rounds of redrawing before a task is left for `validate` to refuse
SHOWN = 4000                             # longest feedback per piece, in characters

CONTRACT = f"""Write Python 3, using only the standard library. The answer is a set of modules, called pieces.
The piece NAME is the module NAME.py. It must define a function NAME(xs) that takes a tuple of integers and returns a \
tuple of integers. A piece uses another one by importing it, for example `from other import other`. Imports must not \
form a circle. A name is lower-case and must not be the name of a standard module. The final result is the piece \
`target`: its function target(xs) is tested on inputs you do not see, of 0 to 12 integers that may be negative.
A series is a list of integers that may be empty. Each rule makes a new series from older ones and leaves those as \
they were. After every rule, only the first {KEEP} values are kept and each is replaced by its remainder modulo {MOD}, \
so that it lies from 0 to {MOD - 1}. A remainder is never negative."""


class CodeDomain:
    name = "code"
    check_limit_s = LIMITS.wall_s

    # ---- making tasks ------------------------------------------------------------------------

    def make(self, knobs: Knobs, kind: str, seed: int, index: int) -> Task:
        rng = random.Random(seed)
        graph = build_graph(knobs, rng)
        names = [f"n{i + 1:02d}" for i in range(knobs.nodes - 1)] + ["target"]
        deps = {n: [names[j] for j in graph[i]] for i, n in enumerate(names)}
        parts = {n: draw_part(deps[n], knobs.hardness, rng) for n in names}
        public = [draw_input(rng, size, wide) for size, wide in ((2, False), (3, False), (4, True))]
        hidden = draw_hidden(rng, HIDDEN, public)
        redraws: list[list[str]] = []
        for _ in range(REDRAWS):
            reference = {n: source(n, parts[n]) for n in names}
            broken = {n: {source(n, p): what for what, p in reversed(variants(parts[n], unused(names, n, deps)))}
                      for n in names}
            left = survivors(reference, broken, hidden)
            if left and len(hidden) == HIDDEN:
                hidden += draw_hidden(rng, MORE, public + hidden)
                left = survivors(reference, left, hidden)
            if not left:
                break
            for n in left:
                redraws += [[n, what] for what in left[n].values()]
                parts[n] = draw_part(deps[n], knobs.hardness, rng)

        shown, answers = outputs(reference, public), outputs(reference, hidden)
        words = draw_words(rng, names, parts)
        nodes = tuple(Node(n, tuple(deps[n]), statement(n, parts[n]), interface(n, deps[n], words)) for n in names)
        goal = f"`target(xs)` returns series {words['target'][-1]}, as the task text defines it."
        return Task(
            id=f"code-{kind}-{knobs.nodes:03d}-{index:04d}", domain="code", kind=kind, steps=knobs.nodes, seed=seed,
            knobs=knobs, nodes=nodes, reference=reference,
            broken=tuple(Broken(n, what, text, outputs({n: text}, public, {m: shown[m] for m in ancestors(deps, n)})
                                == {n: shown[n]})
                         for n in names for text, what in broken[n].items() if text != reference[n]),
            shared={"goal": goal, **texts(nodes, flat_rules(names, parts, words, rng), goal, public, shown)},
            private={"public": listed(public), "hidden": listed(hidden),
                     "public_outputs": shown, "hidden_outputs": answers,
                     "parts": {n: [listed(p.terms), p.plus, [[r, list(a)] for r, a in p.rules]]
                               for n, p in parts.items()},
                     "redraws": redraws})

    def validate(self, task: Task) -> list[str]:
        problems = []
        names, inputs = [n.name for n in task.nodes], task.private["public"] + task.private["hidden"]
        for level in ("visible", "final"):                              # the reference, through the real box
            got = self.check(task, WHOLE, task.reference, level, "hidden")
            if not got.ok or set(got.used) != set(names):
                problems.append(f"reference, {level}: {got.why}, uses {len(got.used)} of {len(names)} modules")
            if level == "final" and got.matched != {n: n for n in names}:
                problems.append("two modules give the same outputs")
        for i, xs in enumerate(inputs):                                 # and against the second implementation
            series = {"xs": tuple(xs)}
            for n in names:
                terms, plus, rules = task.private["parts"][n]
                series[n] = slow(Part(tuple(terms), plus, tuple(rules)), series)
                if list(series[n]) != (task.private["public_outputs"][n] + task.private["hidden_outputs"][n])[i]:
                    problems.append(f"reference and second implementation differ: {n} on {xs}")
        broken: dict[str, dict[str, str]] = {n: {} for n in names}
        for b in task.broken:
            broken[b.node][b.text] = b.kind
        hidden = [tuple(xs) for xs in task.private["hidden"]]
        for n, left in survivors(task.reference, broken, hidden).items():
            problems += [f"broken version survives: {what} in {n}" for what in left.values()]
        for what, text in cheap_answers(task).items():
            if outputs({"target": text}, hidden)["target"] == task.private["hidden_outputs"]["target"]:
                problems.append(f"a cheap answer passes: {what}")
        for n in names:
            program = Program({m: t for m, t in task.reference.items() if m != n}, {})
            if n != "target":
                program.load("target")
                if not program.errors["target"]:
                    problems.append(f"the reference works without {n}")
            program.close()
        return problems

    # ---- showing and checking ----------------------------------------------------------------

    def view(self, task: Task, reveal: str) -> View:
        goals = (tuple(Goal(n.name, n.statement, n.deps) for n in task.nodes) if reveal == "given"
                 else (Goal("target", task.shared["goal"]),))
        return View(task.id, "code", reveal, task.shared[reveal], goals)

    def check(self, task: Task, goal: str, files: dict, level: str, reveal: str) -> Check:
        """Every piece that loads counts as `ok` in a check of the whole; only `matched`, for the log, says more."""
        part = "public" if level == "visible" else "hidden"
        inputs, wanted = task.private[part], task.private[part + "_outputs"]
        name = "target" if goal == WHOLE else goal
        given, status, notes = {}, {}, []
        if goal == WHOLE:
            pieces = {n: t for n, t in files.items() if allowed(n)}
            for n in [n for n in files if n not in pieces]:
                status[n] = "forbidden"
                notes.append(f"{n}: this name is not allowed for a piece, so it was left out")
        else:
            pieces = {goal: files[goal]} if goal in files else {}
            above = ancestors({n.name: n.deps for n in task.nodes}, goal)
            given = {n: [list(pair) for pair in zip(inputs, wanted[n])] for n in above}
        lines, seconds, end = run(pieces, given, inputs, name, every=level == "final")
        rows: dict[str, dict[int, list]] = {n: {} for n in pieces}      # piece -> input number -> what came out
        for line in lines:
            if line[0] == "out" and line[1] in rows:
                rows[line[1]].setdefault(line[2], line[3:])

        why = loading(name, pieces, lines, end, status, notes)
        if why == "ok":
            why = calling(name, rows[name], inputs, wanted[name], end, status, notes)
            if goal != WHOLE:
                status[name] = why
        matched, used = {}, ()
        if level == "final":
            values = {n: [rows[n][i][0] if i in rows[n] else None for i in range(len(inputs))] for n in pieces}
            matched = {n: node for n in pieces for node in wanted if same(values[n], wanted[node])}
        if why == "ok":
            called = next((line[1] for line in lines if line[0] == "used"), [])
            used = tuple(n for n in [*given, *pieces] if n in called)
        # A final check says nothing: an error message could carry a hidden input out.
        feedback = "\n\n".join(notes).encode("utf-8", "replace").decode() if level == "visible" else ""
        return Check(why == "ok", why, feedback, status, used, matched, seconds)


# ---- parts of making ---------------------------------------------------------------------------

def listed(rows) -> list:
    return [list(row) for row in rows]                 # as JSON gives it back


def draw_input(rng: random.Random, size: int, wide: bool) -> tuple[int, ...]:
    return tuple(rng.randint(-1000, 1000) if wide else rng.randint(0, 9) for _ in range(size))


def draw_hidden(rng: random.Random, count: int, taken: list) -> list[tuple[int, ...]]:
    """New inputs of length 0 to 12: the edge cases first, then half from a small range and half from a full one."""
    found: list[tuple[int, ...]] = [] if () in taken else [(), draw_input(rng, 1, True), (rng.randint(1, 9),) * 7]
    while len(found) < count:
        xs = draw_input(rng, rng.randint(2, 12), len(found) % 2 == 0)
        if xs not in found and xs not in taken:
            found.append(xs)
    return found


def unused(names: list[str], name: str, deps: dict) -> list[str]:
    """Earlier modules that `name` does not build on, nearest first: what it could wrongly use."""
    return [n for n in reversed(names[:names.index(name)]) if n not in deps[name]]


def outputs(pieces: dict, inputs: list, given: dict = {}) -> dict[str, list]:
    """What our own modules return, None for an error. Runs them in this process: never call it with an agent's text."""
    program = Program(pieces, {n: list(zip(inputs, table)) for n, table in given.items() if n not in pieces})
    try:
        for name in pieces:
            program.load(name)
        return {n: [program.call(n, xs)[0] for xs in inputs] for n in pieces}
    finally:
        program.close()


def survivors(reference: dict, broken: dict, inputs: list) -> dict[str, dict[str, str]]:
    """The broken versions that some hidden input should catch but none does, at the module itself or at the target."""
    right = outputs(reference, inputs)
    tables = {n: list(zip(inputs, right[n])) for n in reference}
    found: dict[str, dict[str, str]] = {}
    for name, versions in broken.items():
        after = {name}                                 # the module and everything that builds on it
        for n, text in reference.items():
            if after & set(imports(text)):
                after.add(n)
        given = {n: t for n, t in tables.items() if n not in after}
        for text, what in versions.items():
            program = Program({**{n: t for n, t in reference.items() if n in after}, name: text}, given)
            program.load("target")
            for n in (name, "target"):
                if all(program.call(n, xs)[0] == right[n][i] for i, xs in enumerate(inputs)):
                    found.setdefault(name, {})[text] = what
                    break
            program.close()
    return found


def imports(text: str) -> list[str]:
    return [line.split()[1] for line in text.split("\n") if line.startswith("from ")]


def cheap_answers(task: Task) -> dict[str, str]:
    """Answers that take no work, as target modules."""
    wanted = [tuple(v) for v in task.private["hidden_outputs"]["target"]]
    table = {tuple(xs): tuple(v) for xs, v in zip(task.private["public"], task.private["public_outputs"]["target"])}
    return {what: f"def target(xs):\n    return {value}\n" for what, value in {
        "constant": Counter(wanted).most_common(1)[0][0], "echo": "xs", "empty": (),
        "public examples as a table": f"{table}.get(xs, ())"}.items()}


# ---- what agents read --------------------------------------------------------------------------

def statement(name: str, part: Part) -> str:
    calls = [(f"`{t}`" if t == "xs" else f"`{t}(xs)`", w) for t, w in part.terms]
    rules = [sum_english(calls, part.plus)] + [STEPS[r].english(*params) for r, params in part.rules]
    return "\n".join([f"`{name}(xs)` returns the series that these rules make, one after the other. After every rule, "
                      f"keep the first {KEEP} values, each modulo {MOD}.",
                      *(f"{i}. {rule[0].upper()}{rule[1:]}." for i, rule in enumerate(rules, 1))])


def draw_words(rng: random.Random, names: list[str], parts: dict) -> dict[str, list[str]]:
    """An invented word for every series that is made along the way; a module's last one is its result."""
    fresh = [a + b + c + d for a in "bdfgklmnprtv" for b in "aeiou" for c in "bdfgklmnprtv" for d in "aiou"]
    rng.shuffle(fresh)
    return {n: [fresh.pop() for _ in range(1 + len(parts[n].rules))] for n in names}


def flat_rules(names: list[str], parts: dict, words: dict, rng: random.Random) -> list[str]:
    """One line per rule, in random order: nothing shows which rules belong together."""
    lines = []
    for n in names:
        terms = [("the input `xs`" if t == "xs" else f"series {words[t][-1]}", w) for t, w in parts[n].terms]
        lines.append(f"- Series {words[n][0]}: {sum_english(terms, parts[n].plus)}.")
        lines += [f"- Series {new}: start from series {old}; {STEPS[rule].english(*params)}."
                  for old, new, (rule, params) in zip(words[n], words[n][1:], parts[n].rules)]
    rng.shuffle(lines)
    return lines


def interface(name: str, deps: list[str], words: dict) -> str:
    uses = " and ".join(f"`{d}(xs)`" for d in deps) or "no other module"
    return f"`{name}(xs)` returns series {words[name][-1]}; it calls {uses}"


def texts(nodes: tuple[Node, ...], flat: list[str], goal: str, public: list, shown: dict) -> dict[str, str]:
    def examples(name):
        return "\n".join(["Examples:", *(f"{name}({xs}) == {tuple(out)}" for xs, out in zip(public, shown[name]))])
    rules = "\n".join(["The rules, in no particular order:", *flat])
    modules = "\n".join(["The modules to write:", *(f"- {n.interface}" for n in nodes)])
    return {"given": "\n\n".join([CONTRACT, "The modules to write, one piece each:",
                                  *(f"{n.statement}\n{examples(n.name)}" for n in nodes)]),
            "interfaces": "\n\n".join([CONTRACT, goal, modules, rules, examples("target")]),
            "hidden": "\n\n".join([CONTRACT, goal + " How to split the work into pieces is up to you.", rules,
                                   examples("target")])}


# ---- parts of checking -------------------------------------------------------------------------

def allowed(name: str) -> bool:
    return bool(NAME.fullmatch(name)) and name != "runner" and name not in sys.stdlib_module_names


def ancestors(deps: dict, name: str) -> list[str]:
    found, todo = set(), list(deps[name])
    while todo:
        n = todo.pop()
        if n not in found:
            found.add(n)
            todo += deps[n]
    return [n for n in deps if n in found]


def run(pieces: dict, given: dict, inputs: list, first: str, every: bool) -> tuple[list, float, str]:
    """The runner's lines, the seconds it took, and what a missing line means: timeout, too_big or error."""
    if not pieces:
        return [], 0.0, "error"
    order = sorted(pieces, key=lambda n: n != first)
    job = {"order": order, "call": order if every else [first], "pieces": pieces, "given": given, "inputs": inputs}
    try:
        got = run_box({"runner.py": RUNNER}, ["python3", "-I", "-S", "runner.py"], LIMITS, json.dumps(job).encode())
    except BoxError as e:
        raise HarnessFault(f"box: {e}") from e
    lines = []
    for raw in got.stdout.split(b"\n"):
        try:
            line = json.loads(raw)
            if well_formed(line):
                lines.append(line)
        except (ValueError, RecursionError):           # cut off, or not written by the runner
            pass
    if ["ready"] not in lines:
        raise HarnessFault(f"runner did not start: {got.stderr[-500:]!r}")
    end = "too_big" if got.too_big else "timeout" if got.timed_out else "error"
    return lines, got.seconds, end


SHAPES = {"ready": [], "loading": [str], "loaded": [str, str], "out": [str, int, object, str, str], "used": [list]}


def well_formed(line) -> bool:
    """Code in the box can print what it likes, so nothing about its lines is taken for granted."""
    if type(line) is not list or not line or type(line[0]) is not str or line[0] not in SHAPES:
        return False
    shape = SHAPES[line[0]]
    return len(line) == 1 + len(shape) and all(isinstance(v, t) for v, t in zip(line[1:], shape))


def loading(name: str, pieces: dict, lines: list, end: str, status: dict, notes: list) -> str:
    """Whether the piece asked about loads. Adds a status for every piece, and notes on those that do not load."""
    loaded = {line[1]: line[2] for line in lines if line[0] == "loaded"}
    stopped = [line[1] for line in lines if line[0] == "loading" and line[1] not in loaded][-1:]
    for n in pieces:
        status[n] = "ok" if loaded.get(n) == "" else end if n in stopped else "error"
        if n in stopped:
            notes.append(f"{n}: stopped the program while it was loaded ({end})")
        elif n not in loaded:
            notes.append(f"{n}: not reached, because the program stopped before ({end})")
        elif loaded[n]:
            notes.append(f"{n}: does not load\n{loaded[n][:SHOWN]}")
    if name not in pieces:
        notes.append(f"there is no piece named {name} yet")
        return "missing"
    return status[name] if name in loaded else end


def calling(name: str, rows: dict, inputs: list, wanted: list, end: str, status: dict, notes: list) -> str:
    """Whether the piece gives what is wanted: `ok`, or what went wrong first. Marks a piece that raised an error."""
    why = "ok"
    for i, (xs, want) in enumerate(zip(inputs, wanted)):
        call = f"{name}({tuple(xs)})"
        if i not in rows:
            notes.append(f"{call} did not finish: {end}")
            return end if why == "ok" else why
        value, error, culprit = rows[i]
        if error:
            status[culprit if culprit in status else name] = "error"
            notes.append(f"{call} raised an error\n{error[:SHOWN]}")
        elif not same(value, want):
            notes.append(f"{call} gave {plain(value)}, expected {tuple(want)}")
        else:
            continue
        why = ("error" if error else "wrong") if why == "ok" else why
    return why


def same(value, want) -> bool:
    """Equal, and really made of plain integers: True is not 1."""
    return value == want and json.dumps(value) == json.dumps(want)


def plain(value) -> str:
    try:
        return str(tuple(value) if type(value) is list else value)[:SHOWN]
    except RecursionError:
        return "a deeply nested value"
