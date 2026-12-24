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
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from pathlib import Path

from orchbench.box import BoxError, BoxResult, Limits, run_box
from orchbench.graph import ancestors, build_graph
from orchbench.lean.families import FAMILIES, fill
from orchbench.types import WHOLE, Broken, Check, Files, Goal, HarnessFault, Knobs, Node, Task, View

TOOLCHAIN = Path(os.environ.get("LEAN_HOME", "/home/user/tools/lean"))
BUILD = Path(__file__).parents[2] / "build" / "lean"
CHECKER = Path(__file__).with_name("Check.lean")
LIMITS = Limits(300, 600, 16000, 64, 50)
LEAN = ["stdbuf", "-oL",                 # line by line, so that nothing said is lost when Lean is stopped
        "lean", "-M", "3000", "-DmaxErrors=0", "--json", "-o", "Solution.olean", "Solution.lean"]
ROUNDS = 4                              # per check: compiles to find broken pieces; as many more to find the order
MESSAGE = 1500                          # characters kept of one message of Lean's
PIECE = re.compile(r"[a-z][A-Za-z0-9_]{0,99}")
UNKNOWN = re.compile(r"(?i:unknown) (?:identifier|constant) `(?:_root_\.)?(\w+)")
OUTSIDE = re.compile(r'/-|--[^\n]*|\'\\?"\'|"(?:\\.|[^"\\])*"?', re.S)       # where a comment or a string starts
INSIDE = re.compile("/-|-/")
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
digits and `_`, at most 100. A piece may use the theorem of any other piece by its name, but not in a circle.
The definitions are in the namespace `T`: write `T.` before their names.
`sorry`, new axioms and `native_decide` are refused."""


def code(text: str) -> str:
    """The text without its comments and strings."""
    out, depth, at = [], 0, 0
    while m := (INSIDE if depth else OUTSIDE).search(text, at):
        if not depth:
            out.append(text[at:m.start()])
        depth += {"/-": 1, "-/": -1}.get(m[0], 0)
        at = m.end()
    return " ".join(out if depth else [*out, text[at:]])


def reached(uses: dict[str, set[str]], start: str) -> set[str]:
    """All that `start` uses, and what that uses. Holds `start` itself if it is in a circle."""
    found, todo = set(), [start]
    while todo:
        new = uses.get(todo.pop(), set()) - found
        found |= new
        todo += new
    return found


def order(texts: dict[str, str], rng: random.Random | None = None, needs: dict[str, set[str]] = {}) -> list[str]:
    """The names, each after those its text mentions; otherwise as given, or at random. A mention can mislead
    (a local name, say), so a circle is broken at a piece whose `needs` are met: what it is known to use."""
    uses = {n: set(re.findall(r"\w+", code(t))) & texts.keys() - {n} | needs.get(n, set()) & texts.keys()
            for n, t in texts.items()}
    left, out = list(texts), []
    while left:
        ready = [n for n in left if not uses[n] & set(left)]
        if not ready:
            reach = {n: reached({m: uses[m] & set(left) for m in left}, n) for n in left}
            circle = [n for n in left if all(n in reach[m] for m in reach[n])]       # it uses nothing but itself
            ready = [min((n for n in circle if not needs.get(n, set()) & set(left)), key=lambda n: n == "target")]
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


@dataclass
class Found:
    """What is known so far about the pieces of an answer."""
    files: Files
    broken: dict[str, str] = field(default_factory=dict)        # piece -> what is wrong with it
    said: dict[str, list[str]] = field(default_factory=dict)    # broken piece -> the messages on it
    stated: dict[str, str] = field(default_factory=dict)        # piece -> its bare statement, as Lean read it
    placed: list[str] = field(default_factory=list)             # the pieces in the last file compiled, in order

    def blame(self, piece: str, kind: str, texts: list[str]):
        self.broken[piece] = f"{kind}: {texts[0][:200].splitlines()[0]}"
        self.said[piece] = texts[:3]

    def innocent(self, said: str) -> bool:
        """Does our checker only complain of the bare statement that stands for a broken piece?"""
        m = re.fullmatch(r"axiom P_(\w+)\.(\w+)", said)
        return bool(m) and m[1] == m[2] and m[1] in self.broken


def refused(name: str, text: str, given: bool) -> str:
    """Why this piece is not even compiled, if so."""
    if not PIECE.fullmatch(name):
        return "not a name for a piece"
    if re.search(r"^[^\S\n]*import\b", code(text), re.M):       # a comment may begin a line with that word
        return "import"
    if not given and re.search(r"\bT\.S_", code(text)):       # whether or not there is a step of that name
        return "names that start with T.S_ are taken"
    return ""


def compile_pieces(boxes: Boxes, head: list[str], found: Found, goal: str, statement: str, links: dict[str, str]):
    """Lean writes no compiled file if anything fails. So a broken piece is replaced by its bare statement, and
    the rest is compiled again. Returns the compiled file, or None; `found` then has what is wrong."""
    files, broken, stated = found.files, found.broken, found.stated
    needs, in_order, careful = defaultdict(set), True, False

    def text_of(lines: list[str]) -> dict[str, bytes]:
        return {"Solution.lean": "\n".join([*lines, ""]).encode(errors="replace")}

    for turn in range(2 * ROUNDS):
        found.placed = order({p: t for p, t in files.items() if p not in broken or p in stated}, needs=needs)
        if not found.placed or broken.keys() >= files.keys():
            return None
        rows: list[tuple[str, str | None, str]] = [(line, None, "") for line in head]    # line, its piece, its part
        for p in found.placed:
            text = f"axiom {p} {stated[p]}" if p in broken else files[p]
            rows += [("#eval (IO.sleep 100 : IO Unit)", None, "")] * careful
            rows += [(f"namespace P_{p}", p, ""), *((line, p, "text") for line in text.split("\n"))]
            rows += [(f"end P_{p}", p, ""), (f"set_option pp.all true in #check @P_{p}.{p}", p, "statement")]
            rows += [(f"export P_{p} ({p})", p, "")]
        if goal in files and goal not in broken:
            rows.append((f"theorem goal : T.{statement} := {goal}", goal, "goal"))
        r = boxes.run(text_of([line for line, _, _ in rows]), LEAN, links)
        olean, errors, passed, unknown = r.files.get("Solution.olean", b""), defaultdict(list), set(), set()
        for m in messages(r.stdout):
            line = m["pos"]["line"]
            _, p, part = rows[line - 1] if 1 <= line <= len(rows) else ("", None, "")     # no piece: past the end
            sorry = part == "text" and "declaration uses `sorry`" in m["data"]
            if part == "statement":                 # Lean got past the text of this piece
                passed.add(p)
                if m["severity"] == "information":
                    stated[p] = ": " + m["data"].split(" : ", 1)[-1]
            if sorry or m["severity"] == "error" and not (part == "goal" and p in errors):
                first = rows.index((f"namespace P_{p}", p, "")) + 1 if part == "text" else 0
                where = f"line {line - first}: " if part == "text" else ""
                kind = "forbidden" if sorry else {"goal": "wrong", "statement": "missing"}.get(part, "error")
                errors[p].append((kind, where + (m["data"].strip() or "?")[:MESSAGE]))
                unknown |= {(p, name) for name in UNKNOWN.findall(m["data"])}
        ended = not r.timed_out and not r.too_big
        if ended and r.code == 0 and olean and not errors and passed.issuperset(found.placed):
            return olean
        errors.pop(None, None)
        if ended and r.code and not errors:
            own = Boxes(60).run(text_of(head), LEAN, links)        # not in `seconds`, and with time of its own
            if own.code and not own.timed_out:
                raise HarnessFault("Lean does not compile our own lines")
        late = [p for p in found.placed if p not in passed]
        if late and not r.timed_out and not careful:    # if Lean was stopped at once, its last words are lost:
            careful = True                              # once more, with a pause before each piece
            continue
        # A piece that lacks one placed after it was put too early: once more, in a better order.
        place = found.placed.index
        early = {(p, q) for p, q in unknown if p in passed and q in found.placed and place(q) > place(p)}
        reorder = in_order and turn < ROUNDS and early
        if reorder:
            for p, q in early:
                needs[p].add(q)
            if any(p in reached(needs, p) for p in list(needs)):   # they do use each other: blame the first
                needs, in_order = defaultdict(set), False
            errors.clear()
        # Lean stopped, or read past an end: that is the fault of the first piece it did not get past.
        why = ("timeout" if r.timed_out else "too_big" if r.too_big
               else "missing" if r.code == 0 and olean.startswith(b"olean") else "error")
        if late and late[0] not in errors:
            errors[late[0]] = [(why, "Lean did not get past the end of this piece")]
            if m := re.search(rf"\btheorem\s+{late[0]}\b(.*?):=", code(files[late[0]]), re.S):
                stated.setdefault(late[0], m[1])
        elif not errors and not reorder:            # nothing left to tell them apart by
            errors |= {p: [(why, "no verdict from Lean")]
                       for p in ([goal] if r.timed_out and goal in found.placed else found.placed)}
        for p, rows_said in errors.items():
            if p in broken:                         # its statement does not stand alone
                stated.pop(p, None)
            else:
                found.blame(p, rows_said[0][0], [text for _, text in rows_said])
        if boxes.seconds >= boxes.limit:
            break
    for p in late:
        if p not in broken:
            found.blame(p, why, ["Lean did not get to this piece"])
    return None


def messages(stdout: bytes) -> list[dict]:
    out = []
    for line in stdout.decode(errors="replace").split("\n"):
        try:
            m = json.loads(line[max(0, line.rfind('{"caption":')):])        # what a child printed may stand before it
            out.append({"pos": {"line": int(m["pos"]["line"])}, "severity": str(m["severity"]),
                        "data": str(m["data"]).encode(errors="replace").decode()})
        except Exception:               # the agent's own code can print anything, also what breaks the reader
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
        boxes, found = Boxes(self.check_limit_s), Found(files)
        for p, text in files.items():
            if why := refused(p, text, given):
                found.blame(p, "forbidden", [why])
        built = self._build(task)
        # Without the steps given, nothing that knows them comes near what an agent is told.
        links = {"Task.olean": str(built / "Task.olean"), "Steps.olean": str(built / "Steps.olean")}
        shown = links if given else links | {"Steps.olean": links["Task.olean"]}
        head = ["import Task", *(["import Steps"] if given else []),
                *(f"axiom {n.name} : {n.statement}" for n in task.nodes if n.name in assumed)]

        def result(ok, why, reply={}, note=""):
            """`why` counts only if every piece compiled, and so does `note`."""
            if found.broken:
                ok, why = False, min((s.split(":")[0] for s in found.broken.values()), key=KINDS.index)
            pieces = {p: found.broken.get(p) or self._status(reply, p, found) for p in files}
            if pieces.get(goal) == "ok" and reply.get("why") in ("missing", "wrong statement"):
                pieces[goal] = f"{kind_of(reply['why'])}: does not end in the goal"
            matched = {p: m for p, m in reply.get("matched", {}).items() if pieces[p] == "ok"}
            if reply and pieces.get(goal) == "ok":      # Lean accepted it as proof of the goal, however it was worded
                matched[goal] = statement.removeprefix("S_").replace("Target", "target")
            parts = [f"{p}:\n" + "\n".join(found.said[p]) for p in files if p in found.said]
            return Check(ok, why, "\n\n".join(parts or [note]), pieces, tuple(reply.get("used", ())), matched,
                         boxes.seconds)

        for _ in range(ROUNDS):
            olean = compile_pieces(boxes, head, found, goal, statement, links if given else
                                   {"Task.olean": links["Task.olean"]})
            if olean is None:
                return result(False, "error")
            reply = self._ask(boxes, olean, shown, statement, found, assumed)
            faults = {} if reply["ok"] else self._faults(reply, found)
            if not faults:
                break
            for p, said in faults.items():          # compile again with their bare statements, for the others' sake
                found.blame(p, "forbidden", [said])
        if final and not given and "pieces" in reply:     # which steps they are: for our log alone, never on a setup's time
            reply["matched"] = self._ask(Boxes(self.check_limit_s), olean, links, statement, found,
                                         assumed).get("matched", {})
        if not reply["ok"]:
            return result(False, kind_of(reply["why"]), reply, f"Checker: {reply['why']}"[:MESSAGE])
        verdict = self._second_kernel(boxes, olean, shown) if final and not found.broken else "agrees"
        if verdict == "rejects":
            return result(False, "wrong", reply)
        return result(True, "ok" if verdict == "agrees" else "ok, second kernel declined", reply)

    def _ask(self, boxes: Boxes, olean: bytes, links: dict[str, str], statement: str, found: Found,
             assumed: list[str]) -> dict:
        """Our own checker's reply on a compiled file."""
        r = boxes.run({"Solution.olean": olean},
                      ["env", "LD_LIBRARY_PATH=/ro/lib/lean", "./check", statement,
                       *(p for p in found.files if p not in found.broken), "--", *assumed],
                      links | {"check": str(self._checker())})
        if r.code in (3, 126, 127) and not r.timed_out:
            raise HarnessFault(f"the Lean checker did not run: {r.stderr.decode(errors='replace')[-300:]}")
        try:
            return json.loads(r.stdout)
        except ValueError:              # it ran out of time or memory, or broke on this file
            return {"ok": False, "why": "timeout" if r.timed_out else "error"}

    @staticmethod
    def _faults(reply: dict, found: Found) -> dict[str, str]:
        """The pieces to blame for the axioms that pieces rest on; {} if that is each piece's own doing."""
        faults, resting = {}, set()
        for p in found.placed:
            said = reply.get("pieces", {}).get(p, "ok")
            if not said.startswith("axiom ") or found.innocent(said):
                continue
            resting.add(p)
            owner = re.match(r"axiom P_(\w+)\.", said)
            if owner and owner[1] in found.files.keys() - found.broken.keys():
                faults[owner[1]] = said
            elif not faults:            # no telling whose it is; but all before this piece are free of it
                faults[p] = said
        return {} if faults.keys() == resting else faults

    @staticmethod
    def _status(reply: dict, piece: str, found: Found) -> str:
        """What our checker said of one piece; without a reply, Lean had no complaint."""
        said = reply.get("pieces", {}).get(piece, reply.get("why", "ok"))
        if said == "ok" or found.innocent(said):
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
