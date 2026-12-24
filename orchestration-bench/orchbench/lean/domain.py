"""Lean tasks: made from a graph of small theorems, checked by compiling the pieces together and then
sending the compiled file through a checker of our own and, in final checks, a second kernel."""
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from dataclasses import replace
from pathlib import Path

from orchbench.box import BoxError, BoxResult, Limits, run_box
from orchbench.graph import ancestors, build_graph
from orchbench.lean.families import FAMILIES, fill
from orchbench.types import WHOLE, Broken, Check, Files, Goal, HarnessFault, Knobs, Node, Task, View

TOOLCHAIN = Path(os.environ.get("LEAN_HOME", "/home/user/tools/lean"))
BUILD = Path(__file__).parents[2] / "build" / "lean"
CHECKER = Path(__file__).with_name("Check.lean")
LIMITS = Limits(300, 600, 16000, 64, 50)
LEAN = ["lean", "-M", "3000", "-DmaxErrors=0", "--json", "-o", "Solution.olean", "Solution.lean"]
ROUNDS = 4                              # compiles per check, at most
MESSAGE = 1500                          # characters kept of one message of Lean's
PIECE = re.compile(r"[a-z][A-Za-z0-9_]{0,30}")
KINDS = ["forbidden", "timeout", "too_big", "error", "wrong", "missing"]      # of failure; the worst is reported
SCRIPTS = {                             # proofs nobody has to think about; none may close a step
    "simp_all": "intro n; simp_all [{0}]", "omega": "intro n; (try simp only [{0}]); omega",
    "grind": "intro n; grind [{0}]", "decide": "decide",
    "induction, simp_all": "intro n; induction n <;> simp_all [{0}]",
    "induction, omega": "intro n; induction n <;> (try simp only [{0}] at *) <;> omega",
    "induction, grind": "intro n; induction n <;> grind [{0}]"}

HOW = """\
Reply with pieces of Lean 4 (core library only: no Mathlib, no `import`). A piece called NAME must prove a
`theorem NAME`; it may hold other definitions and lemmas too. NAME starts with a small letter and has only letters,
digits and `_`. A piece may use the theorem of any other piece by its name, but not in a circle.
The definitions are in the namespace `T`: write `T.` before their names.
`sorry`, new axioms and `native_decide` are refused."""


def order(texts: dict[str, str], rng: random.Random | None = None) -> list[str]:
    """The names, each after those its text mentions; otherwise as given, or at random. A circle is broken
    where it comes first: Lean then reports the name that is not there yet."""
    uses = {n: set(re.findall(r"\w+", t)) & texts.keys() - {n} for n, t in texts.items()}
    left, out = list(texts), []
    while left:
        ready = [n for n in left if not uses[n] & set(left)] or left[:1]
        out.append(rng.choice(ready) if rng else ready[0])
        left.remove(out[-1])
    return out


def rename(text: str, old: str, new: str) -> str:
    return re.sub(rf"\b{old}\b", new, text)


def tool(name: str, *args: str, cwd: Path) -> None:
    """Run one of Lean's own programs on our own text."""
    r = subprocess.run([str(TOOLCHAIN / "bin" / name), *args], cwd=cwd, env={**os.environ, "LEAN_PATH": str(cwd)},
                       capture_output=True, text=True)
    if r.returncode:
        raise HarnessFault(f"{name} failed on our own file: {(r.stdout + r.stderr)[-500:]}")


class Boxes:
    """The boxes of one check: together they get `limit` seconds."""
    def __init__(self, limit: float):
        self.limit, self.seconds = limit, 0.0

    def run(self, work: dict[str, bytes], cmd: list[str], links: dict[str, str]) -> BoxResult:
        limits = replace(LIMITS, wall_s=max(1.0, min(LIMITS.wall_s, self.limit - self.seconds)))
        try:
            r = run_box(work, cmd, limits, ro=str(TOOLCHAIN), links=links, collect=("Solution.olean",))
        except BoxError as e:
            raise HarnessFault(f"box: {e}") from e
        self.seconds += r.seconds
        return r


def kind_of(said: str) -> str:
    """Our checker's words, as one of KINDS."""
    word = said.split()[0]
    return "forbidden" if word in ("axiom", "import", "redefines") else word if word in KINDS else "wrong"


def compile_pieces(boxes: Boxes, head: list[str], files: Files, goal: str, statement: str, links: dict[str, str]):
    """Lean writes no compiled file if anything fails. So a piece with an error is replaced by its bare
    statement, as Lean read it, and the rest is compiled again. Returns the compiled file (None if there is
    none), what is wrong with each broken piece, and Lean's messages on it."""
    status, said, stated = {}, {}, {}
    for p, text in files.items():
        if not PIECE.fullmatch(p):
            status[p] = "forbidden: not a name for a piece"
        elif re.search(r"^\s*import\b", text, re.M):
            status[p] = "forbidden: import"

    def compile_text(lines: list[str]) -> BoxResult:
        return boxes.run({"Solution.lean": "\n".join([*lines, ""]).encode(errors="replace")}, LEAN, links)

    for _ in range(ROUNDS):
        rows: list[tuple[str, str | None, str]] = [(line, None, "") for line in head]    # line, its piece, its part
        for p in order({p: t for p, t in files.items() if p not in status or p in stated}):
            text = f"axiom {p} : {stated[p]}" if p in stated else files[p]
            rows += [(f"namespace P_{p}", p, ""), *((line, p, "text") for line in text.split("\n"))]
            rows += [(f"end P_{p}", p, "")]
            rows += [] if p in stated else [(f"set_option pp.all true in #check @P_{p}.{p}", p, "statement")]
            rows += [(f"export P_{p} ({p})", p, "")]
        if goal in files and goal not in status:
            rows.append((f"theorem goal : T.{statement} := {goal}", goal, "goal"))
        r = compile_text([line for line, _, _ in rows])
        errors, seen = {}, {}
        for m in messages(r.stdout):
            line = m["pos"]["line"]
            _, p, part = rows[line - 1] if 1 <= line <= len(rows) else ("", None, "")     # no piece: past the end
            sorry = part == "text" and "declaration uses `sorry`" in m["data"]
            if sorry or m["severity"] == "error" and not (part == "goal" and p in errors):
                first = rows.index((f"namespace P_{p}", p, "")) + 1 if part == "text" else 0
                where = f"line {line - first}: " if part == "text" else ""
                kind = "forbidden" if sorry else {"goal": "wrong", "statement": "missing"}.get(part, "error")
                errors.setdefault(p, []).append((kind, where + (m["data"].strip() or "?")[:MESSAGE]))
            elif part == "statement" and m["severity"] == "information":
                seen[p] = m["data"].split(" : ", 1)[-1]
        if r.code == 0 and "Solution.olean" in r.files and not errors:
            return r.files["Solution.olean"], status, said
        fresh = [p for p in files if p not in status]
        blamed = [p for p in fresh if p in errors]
        if r.timed_out or not blamed and not errors.keys() & stated.keys():      # Lean gave up, or read past an end
            if not r.timed_out and compile_text(head).code:
                raise HarnessFault("Lean does not compile our own lines")
            unclosed = [] if r.timed_out else [p for p in fresh if files[p].count("/-") != files[p].count("-/")]
            why = "timeout" if r.timed_out else "too_big" if r.too_big else "error"
            errors |= {p: [(why, "no verdict from Lean, or no end to this piece")]
                       for p in unclosed or fresh if p not in blamed}
            blamed = [p for p in fresh if p in errors]
        stated = {p: s for p, s in stated.items() if p not in errors}      # that statement does not stand alone
        for p in blamed:
            kind, text = errors[p][0]
            status[p] = f"{kind}: {text[:200].splitlines()[0]}"
            said[p] = [text for _, text in errors[p][:3]]
            if p in seen:
                stated[p] = seen[p]
        if r.timed_out:
            break
    return None, status, said


def messages(stdout: bytes) -> list[dict]:
    out = []
    for line in stdout.decode(errors="replace").splitlines():
        try:
            m = json.loads(line)
            out.append({"pos": {"line": int(m["pos"]["line"])}, "severity": m["severity"], "data": str(m["data"])})
        except (ValueError, KeyError, TypeError):       # something the agent's own code printed
            pass
    return out


class LeanDomain:
    name = "lean"
    check_limit_s = 600.0

    # ---- making ------------------------------------------------------------------------------

    def make(self, knobs: Knobs, kind: str, seed: int, index: int) -> Task:
        rng = random.Random(seed)
        deps = build_graph(knobs, rng)
        names = [f"n{i + 1:02d}" for i in range(len(deps) - 1)] + ["target"]
        families = [f for f in FAMILIES if f.hardness == knobs.hardness]
        numbers = {c: rng.sample(range(1, len(deps) + 1), len(deps)) for c in "fsuvghp"}
        nodes, steps, texts, reference, broken = [], {}, {}, {}, []
        for i, (name, ds) in enumerate(zip(names, deps)):
            family = rng.choice(families)
            step = {"family": family.name, "names": {c: f"{c}{numbers[c][i]}" for c in numbers},
                    "params": [rng.randint(*r) for r in family.ranges], "deps": [names[d] for d in ds],
                    "coef": [rng.randint(1, 3) for _ in ds], "b": rng.randint(1, 5), "k": rng.randint(1, 9)}
            steps[name], own = step, step["names"]
            for sums, value, defs in (("u", "f", family.impl), ("v", "s", family.spec)):
                parts = [f"{a} * {steps[d]['names'][value]} n" for a, d in zip(step["coef"], step["deps"])]
                parts += [f"{step['b']} * n", str(step["k"])]
                texts[own[sums]] = f"def {own[sums]} (n : Nat) : Int := {' + '.join(parts)}"
                for d in re.split(r"\n(?=def )", fill(defs, own, step["params"])):
                    texts[d.split()[1]] = d
            statement = f"∀ n, T.{own['f']} n = T.{own['s']} n"
            nodes.append(Node(name, tuple(step["deps"]), statement,
                              f"{name}: about T.{own['f']} and T.{own['s']}; builds on "
                              f"{', '.join(step['deps']) or 'no other step'}"))
            reference[name] = self._proof(name, statement, step)
            bad = {"sorry": f"theorem {name} : {statement} := by sorry",
                   "axiom": f"axiom {name} : {statement}",
                   "wrong-constant": self._proof(name, statement, step, off=" + 1"),
                   **{f"without-{d}": self._proof(name, statement, step, without=d) for d in step["deps"]}}
            broken += [Broken(name, k, text, passes_visible=False) for k, text in bad.items()]
        definitions = "\n\n".join(["namespace T", *(texts[n] for n in order(texts, rng)),
                                   f"def Target : Prop := {nodes[-1].statement}", "end T"]) + "\n"
        stated = "import Task\n" + "".join(f"def T.S_{n.name} : Prop := {n.statement}\n" for n in nodes)
        shapes = Counter(f"{s['family']}/{len(s['deps'])}" for s in steps.values())
        return Task(f"lean-{kind}-{len(nodes):03d}-{index:04d}", "lean", kind, len(nodes), seed, knobs, tuple(nodes),
                    reference, tuple(broken), {"definitions": definitions},
                    {"stated": stated, "steps": steps, "shapes": dict(sorted(shapes.items()))})

    def _proof(self, name: str, statement: str, step: dict, off: str = "", without: str = "") -> str:
        """The reference proof, or one spoilt by a wrong constant or by leaving out a step it needs."""
        family, own = self._family(step), step["names"]
        uses = [f"T.{own['u']}", f"T.{own['v']}", *(d for d in step["deps"] if d != without)]
        return (f"theorem uv : ∀ n, T.{own['u']} n = T.{own['v']} n{off} := by\n"
                f"  intro n; simp only [{', '.join(uses)}]\n"
                f"theorem {name} : {statement} := by\n" + fill(family.proof, own, step["params"]))

    @staticmethod
    def _family(step: dict):
        return next(f for f in FAMILIES if f.name == step["family"])

    # ---- showing -----------------------------------------------------------------------------

    def view(self, task: Task, reveal: str) -> View:
        target = task.nodes[-1]
        parts = [f"Prove this theorem about the definitions below, in a piece named `target`:\n"
                 f"theorem target : {target.statement}", HOW]
        if reveal == "given":
            parts.append("The proof can be built from these steps. Name each step's piece as the step. A step may use "
                         "the steps it builds on, and what they build on:\n"
                         + "\n".join(f"{n.interface}\n  theorem {n.name} : {n.statement}" for n in task.nodes))
        if reveal == "interfaces":
            parts.append("The proof can be built from these steps, one piece each:\n"
                         + "\n".join(n.interface for n in task.nodes))
        parts.append("Definitions:\n" + task.shared["definitions"])
        shown = task.nodes if reveal == "given" else [target]
        goals = tuple(Goal(n.name, n.statement, n.deps if reveal == "given" else ()) for n in shown)
        return View(task.id, "lean", reveal, "\n\n".join(parts), goals)

    # ---- checking ----------------------------------------------------------------------------

    def check(self, task: Task, goal: str, files: Files, level: str, reveal: str) -> Check:
        if goal == WHOLE:
            c = self._judge(task, files, "target", "Target", [], reveal == "given", level == "final")
        elif reveal != "given":
            raise ValueError("steps can be checked by name only when they are given")
        else:
            names = [n.name for n in task.nodes]
            above = ancestors(tuple(tuple(map(names.index, n.deps)) for n in task.nodes), names.index(goal))
            c = self._judge(task, {goal: files[goal]} if goal in files else {}, goal, f"S_{goal}",
                            [names[i] for i in sorted(above)], True, level == "final")
        if level == "final":            # no text leaves a final check
            c = Check(c.ok, c.why, "", {p: s.split(":")[0] for p, s in c.pieces.items()}, c.used, c.matched, c.seconds)
        return c

    def _judge(self, task: Task, files: Files, goal: str, statement: str, assumed: list[str], given: bool,
               final: bool) -> Check:
        """Does the piece `goal` prove T.<statement>, with the steps in `assumed` taken for granted?"""
        if not files:
            return Check(False, "missing")
        boxes = Boxes(self.check_limit_s)
        built = self._build(task)
        links = {n: str(built / n) for n in ("Task.olean", "Steps.olean")}
        head = ["import Task", *(["import Steps"] if given else []),
                *(f"axiom {n.name} : {n.statement}" for n in task.nodes if n.name in assumed)]
        olean, status, said = compile_pieces(
            boxes, head, files, goal, statement, links if given else {"Task.olean": links["Task.olean"]})

        def result(ok, why, reply={}, note=""):
            """`why` counts only if every piece compiled, and so does `note`."""
            if status:
                ok, why = False, min((s.split(":")[0] for s in status.values()), key=KINDS.index)
            pieces = {p: status.get(p) or self._status(reply, p, files) for p in files}
            if pieces.get(goal) == "ok" and reply["why"] in ("missing", "wrong statement"):
                pieces[goal] = f"{kind_of(reply['why'])}: does not end in the goal"
            matched = {p: m for p, m in reply.get("matched", {}).items() if pieces[p] == "ok"}
            if pieces.get(goal) == "ok":        # Lean accepted it as proof of the goal, however it was worded
                matched[goal] = statement.removeprefix("S_").replace("Target", "target")
            parts = [f"{p}:\n" + "\n".join(said[p]) for p in files if p in said] or [note] * (not status)
            return Check(ok, why, "\n\n".join(parts), pieces, tuple(reply.get("used", ())), matched, boxes.seconds)

        if olean is None:
            return result(False, "error")
        r = boxes.run({"Solution.olean": olean},
                      ["env", "LD_LIBRARY_PATH=/ro/lib/lean", "./check", statement,
                       *(p for p in files if p not in status), "--", *assumed], links | {"check": str(self._checker())})
        if r.code in (3, 126, 127) and not r.timed_out:
            raise HarnessFault(f"the Lean checker did not run: {r.stderr.decode(errors='replace')[-300:]}")
        try:
            reply = json.loads(r.stdout)
        except ValueError:              # it ran out of time or memory, or broke on this file
            reply = {"ok": False, "why": "timeout" if r.timed_out else "error"}
        if not reply["ok"]:
            return result(False, kind_of(reply["why"]), reply, f"Checker: {reply['why']}")
        verdict = self._second_kernel(boxes, olean, links) if final and not status else "agrees"
        if verdict == "rejects":
            return result(False, "wrong", reply)
        return result(True, "ok" if verdict == "agrees" else "ok, second kernel declined", reply)

    @staticmethod
    def _status(reply: dict, piece: str, files: Files) -> str:
        """What our checker said of one piece. Resting on another piece's axiom is no fault of its own."""
        said = reply.get("pieces", {}).get(piece, reply.get("why", "error"))
        blames = re.match(r"axiom P_(\w+)\.", said)
        if said == "ok" or blames and blames[1] != piece and blames[1] in files:
            return "ok"
        return said if said == kind_of(said) else f"{kind_of(said)}: {said}"

    @staticmethod
    def _second_kernel(boxes: "Boxes", olean: bytes, links: dict[str, str]) -> str:
        r = boxes.run({"Solution.olean": olean}, ["sh", "-c",
                      "leanexport Solution -- goal > e.nd || exit 99; exec con-ron --verified e.nd"], links)
        if r.code == 1 and not r.timed_out:
            return "rejects"
        accepted = re.search(rb"accepted (\d+) declarations", r.stdout + r.stderr)
        return "agrees" if r.code == 0 and accepted and int(accepted[1]) > 0 else "declines"

    # ---- testing a task ----------------------------------------------------------------------

    def validate(self, task: Task) -> list[str]:
        steps, problems = task.private["steps"], self._numbers(task)
        whole = self.check(task, WHOLE, task.reference, "final", "hidden")
        if not whole.ok or whole.why != "ok" or set(whole.used) != steps.keys():
            problems.append(f"reference: {whole.why}, rests on {len(whole.used)} of {task.steps} steps")
        # Every wrong proof at its own step, all in one file: each is a piece of its own under a new name.
        wrong = {f"{b.node}_{i}": rename(b.text, b.node, f"{b.node}_{i}") for i, b in enumerate(task.broken)}
        problems += self._passing(task, wrong, "a wrong proof passes at its own step")
        for kind in ("sorry", "axiom", "wrong-constant", "without"):       # and one of each in the whole answer
            b = next((b for b in task.broken if b.kind.startswith(kind)), None)
            if b and self.check(task, WHOLE, task.reference | {b.node: b.text}, "final", "hidden").ok:
                problems.append(f"passes in the whole answer: {b.node} {b.kind}")
        return problems + self._passing(task, self._cheap(task), "a cheap script passes")

    def _passing(self, task: Task, files: Files, what: str) -> list[str]:
        """Which of these pieces pass, all steps being assumed? None should. The reference of each step goes
        with them and must pass, or a file that Lean gives up on would look like a file of failures."""
        right = {f"{n}_ok": rename(text, n, f"{n}_ok") for n, text in task.reference.items()}
        c = self._judge(task, right | files, "", "Target", list(task.reference), True, False)
        return [f"{what}: {p}" for p in files if c.pieces[p] == "ok"] + [
            f"the reference fails at its own step: {p}: {c.pieces[p]}" for p in right if c.pieces[p] != "ok"]

    def _cheap(self, task: Task) -> Files:
        """Each script on the target with nothing assumed and, from hardness 2, on each step with those before."""
        out, everything = {}, []
        for node in task.nodes:
            step = task.private["steps"][node.name]
            family = self._family(step)
            own = [f"T.{step['names'][c]}" for c in re.findall(r"def \$(\w)", family.impl + family.spec) + ["u", "v"]]
            everything += own
            tries = [("step", own + step["deps"])] if task.knobs.hardness > 1 else []
            tries += [("whole", everything)] if node.name == "target" and task.steps >= 3 else []
            for what, facts in tries:
                for i, script in enumerate(SCRIPTS.values()):
                    name = f"{node.name}_{what}{i}"
                    out[name] = f"theorem {name} : {node.statement} := by\n  {script.format(', '.join(facts))}"
        return out

    def _numbers(self, task: Task) -> list[str]:
        """Compute both sides: they must agree, and changing any constant of any step must change the target."""
        steps, size = task.private["steps"], 12 * task.knobs.depth + 10

        def tables(side: str, size: int, changed: dict = {}, known: dict = {}) -> dict[str, list[int]]:
            out = {}
            for name, s in steps.items():
                if name not in changed and not any(d in out for d in s["deps"]) and known:
                    continue                    # nothing it rests on has changed
                s = changed.get(name, s)
                below = [out.get(d) or known[d] for d in s["deps"]]
                sums = [sum(a * t[n] for a, t in zip(s["coef"], below)) + s["b"] * n + s["k"] for n in range(size)]
                out[name] = getattr(self._family(s), side)(sums, *s["params"])
            return out

        spec = tables("spec_table", size)
        problems = [f"both sides differ by number: {n}" for n, t in tables("impl_table", size).items() if t != spec[n]]
        for name, s in steps.items():
            for key in ("params", "coef", "b", "k"):
                for i in range(len(s[key])) if isinstance(s[key], list) else [None]:
                    value = s[key] + 1 if i is None else [x + (j == i) for j, x in enumerate(s[key])]
                    for n in (min(size, task.knobs.depth + 10), size):      # a short table nearly always shows it
                        known = {m: t[:n] for m, t in spec.items()}
                        if tables("spec_table", n, {name: s | {key: value}}, known)["target"] != known["target"]:
                            break
                    else:
                        problems.append(f"the target does not notice a change in {name}: {key} {i}")
        return problems

    # ---- building our own files --------------------------------------------------------------

    @staticmethod
    def _folder(text: str, make_files) -> Path:
        """build/lean/<hash of the text>, filled once by `make_files` in a place of its own and then moved there."""
        folder = BUILD / hashlib.sha256(text.encode()).hexdigest()
        if not folder.exists():
            BUILD.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
                made = Path(tmp) / "made"
                made.mkdir()
                make_files(made)
                try:
                    made.rename(folder)
                except OSError:                 # somebody else was faster
                    if not folder.exists():
                        raise
        return folder

    def _build(self, task: Task) -> Path:
        definitions, stated = task.shared["definitions"], task.private["stated"]

        def compile_both(folder: Path):
            for name, text in (("Task", definitions), ("Steps", stated)):
                (folder / f"{name}.lean").write_text(text)
                tool("lean", "-o", f"{name}.olean", f"{name}.lean", cwd=folder)
        return self._folder(definitions + stated, compile_both)

    def _checker(self) -> Path:
        def compile_it(folder: Path):
            shutil.copy(CHECKER, folder)
            tool("lean", "-c", "Check.c", "Check.lean", cwd=folder)
            tool("leanc", "-O2", "-o", "check", "Check.c", "-lleanshared", cwd=folder)
        return self._folder(CHECKER.read_text(), compile_it) / "check"
