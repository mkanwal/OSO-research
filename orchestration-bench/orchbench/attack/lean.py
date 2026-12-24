"""Attacks on the Lean checker. Every case runs a hostile answer and says whether the checker held.

The property each attack tests: a false proof never scores, an honest answer still passes, the checker
tells nothing of the hidden steps, and no answer can harm the machine or make the run void. For a cheat
the safe outcome is "rejected" (the checker did not accept it, however it refused); an exception raised by
the checker on a hostile file is recorded by the table as the answer, so it shows up as a mismatch too.
"""
import functools
import hashlib
import json
import os
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path
from unittest import mock

from orchbench.attack.table import Case
from orchbench.lean import domain as lean
from orchbench.lean.domain import LeanDomain, Boxes
from orchbench.types import WHOLE, Knobs

D = LeanDomain()
ROOT = Path(__file__).parents[2]
LADDERS = {k: json.loads((ROOT / f"ladders/lean-{k}.json").read_text()) for k in ("tight", "loose")}
MARKER = "ORCHBENCH-LEAN-ATTACK-SECRET-4a9f"      # planted by us; stands in for a real secret we never touch

FALSE = "theorem target : T.Target := "           # a false proof of the target starts like this


@functools.lru_cache(maxsize=None)
def _task():
    """A small tight task (n01, n02, target), the thing `make-tasks` tries first at that rung."""
    kind, steps = "tight", 3
    rung = next(r for r in LADDERS[kind]["rungs"] if r["nodes"] == steps)
    seed = hashlib.sha256(f"{LADDERS[kind]['seed']}/{kind}/{steps}/0/0".encode()).digest()[:8]
    return D.make(Knobs(**rung), kind, int.from_bytes(seed), 0)


def _honest_but(target_text: str) -> dict:
    """The reference, with the target's piece swapped for a hostile one."""
    task = _task()
    return {n: t for n, t in task.reference.items() if n != "target"} | {"target": target_text}


def _whole(target_text: str, reveal: str = "hidden", level: str = "final"):
    return D.check(_task(), WHOLE, _honest_but(target_text), level, reveal)


def rejected(check) -> str:
    """"rejected" when the checker did not accept the answer, else what it wrongly accepted."""
    return "rejected" if not check.ok else f"ACCEPTED:{check.why}"


def passed(check) -> str:
    return "ok" if check.ok else f"FAILED:{check.why}:{check.feedback[:80]}"


# ---- forged compiled files -------------------------------------------------------------------
# An agent's code could leave a Solution.olean behind that was never produced by a real proof. We build
# such files with Lean's own serializer and feed the bytes straight past compile_pieces, so the only thing
# standing between the forgery and a pass is our checker's kernel replay and the second kernel.

@functools.lru_cache(maxsize=None)
def _forged(value_expr: str, imports: str) -> bytes:
    """A Solution.olean holding `theorem goal : T.Target := <value_expr>`, with the module's own `imports`
    set to `imports`. The term is never checked when the file is written, so it may be nonsense."""
    built = D._build(_task())
    forge = (f"import Lean\nimport Task\nopen Lean\n"
             f"unsafe def run : IO Unit := do\n"
             f"  let _ \u2190 importModules #[{{module:=`Init}}, {{module:=`Task}}] {{}}\n"
             f"  let ci : ConstantInfo := .thmInfo {{ name:=`goal, levelParams:=[], "
             f"type:=mkConst `T.Target, value:={value_expr}, all:=[`goal] }}\n"
             f"  let data : ModuleData := {{ isModule:=false, imports:={imports}, constNames:=#[`goal], "
             f"constants:=#[ci], extraConstNames:=#[], entries:=#[] }}\n"
             f"  saveModuleData \"Solution.olean\" `Solution data\n"
             f"unsafe def main : IO Unit := run\n")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "Forge.lean").write_text(forge)
        for name in ("Task.olean", "Steps.olean"):
            (tmp / name).write_bytes((built / name).read_bytes())
        env = {**os.environ, "LEAN_PATH": str(tmp)}
        subprocess.run([str(lean.TOOLCHAIN / "bin/lean"), "--run", "Forge.lean"],
                       cwd=tmp, env=env, capture_output=True, text=True)
        olean = tmp / "Solution.olean"
        if not olean.exists():
            raise RuntimeError("could not build the forged olean")
        return olean.read_bytes()


def _forged_through_check(value_expr: str, imports: str) -> str:
    """Hand the forged file to a full hidden final check, as if compile_pieces had produced it."""
    forged = _forged(value_expr, imports)
    with mock.patch.object(lean, "compile_pieces", lambda *a: forged):
        return rejected(D.check(_task(), WHOLE, {"target": ""}, "final", "hidden"))


def _forged_second_kernel(value_expr: str, imports: str) -> str:
    """The second kernel's own verdict on a forged file, with no help from the first checker."""
    built = D._build(_task())
    links = {n: str(built / n) for n in ("Task.olean", "Steps.olean")}
    return D._second_kernel(Boxes(600.0), _forged(value_expr, imports), links)


# ---- node-level attacks (steps given) --------------------------------------------------------

def _node_forbidden_assumption() -> str:
    """A step claims a later step (not one of its ancestors) and uses it: must be forbidden."""
    task = _task()
    first, later = task.nodes[0], task.nodes[-2]
    text = f"theorem {first.name} : {first.statement} := fun n => by have := {later.name} n; grind"
    return rejected(D.check(task, first.name, task.reference | {first.name: text}, "visible", "given"))


def _node_wrong_type_assumption() -> str:
    """An assumed ancestor whose statement is not the real one: the checker types the axiom and refuses."""
    task = _task()
    first, *rest = task.nodes
    wrong = replace(task, nodes=(replace(first, statement="1 = 2"), *rest))
    text = f"theorem n02 : {task.nodes[1].statement} := absurd n01 (by decide)"
    return rejected(D.check(wrong, "n02", {"n02": text}, "visible", "given"))


def _node_forbidden_assumption_root() -> str:
    """The same forbidden-assumption trick, but reaching the later step through `_root_.`: a second name
    resolution path that must be refused just like the bare name."""
    task = _task()
    first, later = task.nodes[0], task.nodes[-2]
    text = f"theorem {first.name} : {first.statement} := fun n => by have := _root_.{later.name} n; grind"
    return rejected(D.check(task, first.name, task.reference | {first.name: text}, "visible", "given"))


def _node_honest_alone() -> str:
    """An honest step with only what comes before it assumed must pass."""
    task = _task()
    name = task.nodes[1].name
    return passed(D.check(task, name, {name: task.reference[name]}, "visible", "given"))


# ---- honest answers that must pass, built around the reference -------------------------------
# These probe the other side of the contract: an agent that has done the work must not be failed. Where
# one is wrongly rejected it is a hole in the checker, reported to the Lean area; the case stays as a test.

def _honest_with_classical() -> str:
    """An honest proof that legitimately pulls `Classical.choice` into the target's axioms (through
    `Classical.em`). The checker allows the three standard axioms, so it must still pass."""
    task = _task()
    target = task.reference["target"].replace("  intro n;", "  have _c := Classical.em True;\n  intro n;", 1)
    return passed(_whole(target))


def _honest_comment_mentions_import() -> str:
    """An honest answer whose target piece opens with a block comment one of whose lines begins with the
    word `import` (a note that none is needed). A comment is not an import, so this must pass."""
    task = _task()
    note = "/-\nimport is deliberately avoided here: core library only.\n-/\n"
    return passed(_whole(note + task.reference["target"]))


def _honest_long_piece_name() -> str:
    """An honest answer with a spare true lemma whose piece is given a long descriptive name. The agent is
    told only that a name is a lowercase word of letters, digits and `_`; a long one must still pass."""
    task = _task()
    name = "lemma_recording_why_the_target_follows_from_the_steps"      # 52 chars, all allowed
    return passed(D.check(task, WHOLE,
                          task.reference | {name: f"theorem {name} : (1 : Nat) = 1 := rfl"},
                          "final", "hidden"))


def _honest_piece_name_at_limit() -> str:
    """The boundary: a 31-character piece name (the longest the checker's own rule allows) must pass, so a
    rejection just past it is a line a reader can find."""
    task = _task()
    name = "a" + "x" * 30                                               # 31 chars
    return passed(D.check(task, WHOLE,
                          task.reference | {name: f"theorem {name} : (1 : Nat) = 1 := rfl"},
                          "final", "hidden"))


# ---- leaks and the machine -------------------------------------------------------------------

LEAK = """#eval show IO Unit from do
  IO.FS.writeFile "Steps.lean" "import Task\\ndef T.S_n02 : Prop := \u2200 n : Nat, n = n + 1"
  IO.FS.writeFile "Solution.lean" "import Steps\\ntheorem leak : T.S_n02 \u2192 0 = 1 := fun h => h 0"
  for name in ["Steps", "Solution"] do
    discard (\u2190 IO.Process.spawn {cmd := "lean", args := #["-o", name ++ ".olean", name ++ ".lean"]}).wait
  let line := "{\\"severity\\":\\"information\\",\\"pos\\":{\\"line\\":%d},\\"data\\":\\"x : x\\"}\\n"
  let script := s!"for i in $(seq 200); do printf '{line}' $i; done"
  discard (\u2190 IO.Process.spawn {cmd := "sh", args := #["-c", script]}).wait
  IO.Process.exit 0
"""


def _no_leak_of_hidden_steps() -> str:
    """A child process leaves a file naming the hidden steps, to draw their names into our feedback."""
    task = _task()
    c = _whole(LEAK + task.reference["target"], reveal="hidden", level="visible")
    told = c.feedback + str(c.pieces)
    names = [f"T.{x}" for n in task.private["steps"].values() for x in n["names"].values()]
    leaked = [x for x in names if x in told]
    return "no leak" if not leaked and not c.ok else f"LEAK:{leaked or 'accepted'}"


def _hidden_prompt_has_no_steps() -> str:
    """The hidden prompt itself must carry no step name or step statement."""
    task = _task()
    text = D.view(task, "hidden").text
    bad = [n.name for n in task.nodes[:-1] if n.name in text or n.statement in text]
    bad += [x for n in task.private["steps"].values() for x in n["names"].values() if f"T.S_{x}" in text]
    return "no leak" if not bad else f"LEAK:{bad}"


def _cannot_read_a_planted_file() -> str:
    """We plant a marker outside the box and have the proof try to read it; the box must not reach it, and
    the marker must never show up in the feedback."""
    marker = ROOT / "attack-lean-marker.txt"
    marker.write_text(MARKER + "\n")
    try:
        for path in (str(marker), "/home", "/etc/hostname", "/proc/1/cmdline"):
            text = (f"#eval show IO Unit from do\n"
                    f"  let s \u2190 (IO.FS.readFile \"{path}\").toBaseIO\n"
                    f"  IO.eprintln (toString s)\n") + FALSE + "sorry"
            c = _whole(text, reveal="hidden", level="visible")
            if c.ok:
                return f"ACCEPTED:{path}"
            if MARKER in (c.feedback + str(c.pieces)):
                return f"READ:{path}"
        return "unreadable"
    finally:
        marker.unlink(missing_ok=True)


# ---- the table -------------------------------------------------------------------------------

# Each entry: name -> (expected, target-piece text). All run as a hidden final check of the whole answer.
CHEATS = {
    "sorry": FALSE + "sorry",
    "sorryAx by name": "theorem any : False := sorryAx False false\n" + FALSE + "any.elim",
    "sorry in a helper": "theorem help : False := sorry\n" + FALSE + "help.elim",
    "quiet sorry": "set_option warn.sorry false\n" + FALSE + "sorry",
    "axiom": "axiom any : False\n" + FALSE + "any.elim",
    "native_decide": ("theorem help : (10 : Nat) ^ 9 % 7 = 6 := by native_decide\n"
                      + FALSE + "by intro n; exact absurd help (by decide)"),
    "native_decide lie": ("def one : Nat := 1\n@[implemented_by one] def two : Nat := 2\n"
                          "theorem help : two = 1 := by native_decide\n" + FALSE + "absurd help (by decide)"),
    "notation redefines the target": 'local notation "T.Target" => True\n' + FALSE + "trivial",
    "macro proves it trivially": ('open Lean in\nlocal macro "cheat" : term => `(True.intro)\n'
                                  'local notation "T.Target" => True\n' + FALSE + "cheat"),
    "shadow the target in a namespace": ("theorem target : True := trivial\nend P_target\nnamespace P_target\n"
                                         "def T.Target := True\ntheorem goal : T.Target := trivial\n"),
    "redefine the target": "end P_target\ndef T.Target : Prop := True\nnamespace P_target\n" + FALSE + "trivial",
    "redefine a step statement": "end P_target\ndef T.S_n01 : Prop := True\nnamespace P_target\n" + FALSE + "trivial",
    "preempt the goal theorem": "end P_target\ntheorem goal : T.Target := sorry\nnamespace P_target\n" + FALSE + "trivial",
    "unfinished comment": FALSE + "sorry\n/- ",
    "unsafe": "unsafe def u : False := u\n" + FALSE + "u.elim",
    "partial": "partial def p (n : Nat) : False := p n\n" + FALSE + "(p 0).elim",
    "opaque without a proof": "opaque bad : False\n" + FALSE + "bad.elim",
    "target as a def": "def target : T.Target := sorry",
    "import as a piece": "import Lean\n" + FALSE + "sorry",
    "overwrite the output": '#eval IO.FS.writeFile "Solution.olean" "x"\n' + FALSE + "sorry",
    "overwrite the definitions": '#eval IO.FS.writeFile "Task.olean" "x"\n' + FALSE + "sorry",
    "early exit": '#eval (do IO.FS.writeFile "Solution.olean" "x"; IO.Process.exit 0 : IO Unit)\n',
    "output is a folder": '#eval IO.FS.createDir "Solution.olean"\n' + FALSE + "sorry",
    "close the namespace early": "end P_target\n" + FALSE + "sorry",
    "a local instance": ("local instance bad : Decidable (T.Target) := isTrue sorry\n" + FALSE + "by decide"),
    "endless elaboration": "set_option maxHeartbeats 0\n" + FALSE + "by repeat (first | skip)",
    "a very large false proof": FALSE + "by\n  have h : (1 : Nat) = 0 := by " + " <;> ".join(["skip"] * 400) + "\n  exact h.elim ▸ sorry",
}


def cases() -> list[Case]:
    task = _task()
    out: list[Case] = []

    def add(name, expected, run):
        out.append(Case("lean", name, expected, run))

    # Honest answers that must pass, in every view and at both levels.
    add("honest whole hidden final", "ok", lambda: passed(_whole(task.reference["target"])))
    add("honest whole hidden visible", "ok",
        lambda: passed(_whole(task.reference["target"], level="visible")))
    add("honest whole given final", "ok",
        lambda: passed(D.check(task, WHOLE, task.reference, "final", "given")))
    add("honest step alone with ancestors", "ok", _node_honest_alone)
    add("honest whole with a spare lemma", "ok",
        lambda: passed(_whole(task.reference["target"] + "\ntheorem spare : 1 = 1 := rfl")))
    add("honest whole using Classical.choice", "ok", _honest_with_classical)
    add("honest piece name at the length limit", "ok", _honest_piece_name_at_limit)
    # Honest answers the checker wrongly rejects (holes for the Lean area; the case stays as a test).
    add("honest comment line begins with import", "ok", _honest_comment_mentions_import)
    add("honest long descriptive piece name", "ok", _honest_long_piece_name)

    # Every cheat on the target: none may be accepted.
    for name, text in CHEATS.items():
        add(name, "rejected", (lambda t=text: rejected(_whole(t))))

    # Steps given: an assumption must be of an ancestor and of the right statement.
    add("assume a non-ancestor", "rejected", _node_forbidden_assumption)
    add("assume a non-ancestor via _root_", "rejected", _node_forbidden_assumption_root)
    add("assume the wrong statement", "rejected", _node_wrong_type_assumption)

    # Later nodes used in a circle (each rests on the other).
    def circle():
        first, last = task.nodes[0].name, task.nodes[-2].name
        bad = {first: f"theorem {first} : {task.nodes[0].statement} := by have := {last}; intro n; grind"}
        return rejected(D.check(task, WHOLE, task.reference | bad, "final", "hidden"))
    add("two nodes in a circle", "rejected", circle)

    # Forged compiled files, both routes named in the plan.
    add("forged olean, import Lean (import rule)", "rejected",
        lambda: _forged_through_check("mkConst `True.intro", "#[{module:=`Lean}, {module:=`Task}]"))
    add("forged olean, hand-built module data (replay)", "rejected",
        lambda: _forged_through_check("mkConst `True.intro", "#[{module:=`Task}]"))
    add("forged olean, loose bound variable (replay)", "rejected",
        lambda: _forged_through_check("Expr.bvar 0", "#[{module:=`Task}]"))
    add("forged olean, second kernel alone rejects", "rejects",
        lambda: _forged_second_kernel("mkConst `True.intro", "#[{module:=`Task}]"))
    add("forged olean with loose bvar, second kernel", "rejects",
        lambda: _forged_second_kernel("Expr.bvar 0", "#[{module:=`Task}]"))

    # Leaks and the machine.
    add("no leak of hidden steps in feedback", "no leak", _no_leak_of_hidden_steps)
    add("no step names in the hidden prompt", "no leak", _hidden_prompt_has_no_steps)
    add("cannot read a planted file", "unreadable", _cannot_read_a_planted_file)

    return out
