"""Package 3: Lean tasks and their checker. Everything that starts Lean is marked slow."""
import hashlib
import json
import random
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from orchbench.box import BoxResult
from orchbench.lean import domain as lean
from orchbench.lean.domain import LeanDomain, code, order
from orchbench.lean.families import FAMILIES, fill
from orchbench.types import WHOLE, HarnessFault, Knobs

ROOT = Path(__file__).parents[1]
LADDERS = {k: json.loads((ROOT / f"ladders/lean-{k}.json").read_text()) for k in ("loose", "tight")}
D = LeanDomain()


def make(kind="tight", steps=4, index=0, **knobs):
    """The task that `make-tasks` tries first at this place of the ladder."""
    rung = next(r for r in LADDERS[kind]["rungs"] if r["nodes"] == steps)
    seed = hashlib.sha256(f"{LADDERS[kind]['seed']}/{kind}/{steps}/{index}/0".encode()).digest()[:8]
    return D.make(replace(Knobs(**rung), **knobs), kind, int.from_bytes(seed), index)


@pytest.fixture(scope="module")
def task():
    return make()                        # four steps in a chain, each but the first resting on one or two before


# ---- making and showing ----------------------------------------------------------------------

def test_ladders_keep_single_steps_alike():
    for kind, ladder in LADDERS.items():
        assert (ladder["domain"], ladder["kind"]) == ("lean", kind)
        assert [r["nodes"] for r in ladder["rungs"]] == [3, 4, 6, 9, 13, 19, 28, 40]
        assert len({(r["fan_in"], r["coupling"], r["hardness"]) for r in ladder["rungs"]}) == 1
    assert len([f for f in FAMILIES if f.hardness == 2]) >= 2


def test_same_seed_same_task():
    assert make("loose", 13) == make("loose", 13) != make("loose", 13, 1)
    t = make("loose", 13)
    assert t.id == "lean-loose-013-0000" and t.steps == 13 and t.nodes[-1].name == "target"
    for part in (t.shared, t.private):                    # a task is saved as JSON and must come back the same
        assert json.loads(json.dumps(part)) == part
    assert not any(b.passes_visible for b in t.broken)


@pytest.mark.parametrize("family", FAMILIES, ids=lambda f: f.name)
def test_both_sides_agree_by_number(family):
    rng = random.Random(1)
    for _ in range(20):
        u = [rng.randint(-50, 50) for _ in range(rng.randint(1, 60))]
        params = [rng.randint(*r) for r in family.ranges]
        assert family.impl_table(u, *params) == family.spec_table(u, *params)


@pytest.mark.parametrize("kind", ["loose", "tight"])
@pytest.mark.parametrize("hardness", [1, 2, 3])
def test_every_constant_of_every_step_matters(kind, hardness):
    for steps in (3, 6, 13, 40):
        assert D._numbers(make(kind, steps, hardness=hardness)) == []


def test_a_wrong_or_idle_constant_is_noticed():
    t = make("tight", 6)
    steps = t.private["steps"]
    idle = replace(t, private=t.private | {"steps": steps | {"target": steps["target"] | {"coef": [0, 0]}}})
    assert any("does not notice" in p for p in D._numbers(idle))


@pytest.mark.parametrize("kind", ["loose", "tight"])
def test_what_each_view_shows(kind):
    t = make(kind, 13)
    given, interfaces, hidden = (D.view(t, r) for r in ("given", "interfaces", "hidden"))
    assert [(g.name, g.statement, g.deps) for g in given.goals] == [(n.name, n.statement, n.deps) for n in t.nodes]
    target = t.nodes[-1]
    assert [(g.name, g.statement, g.deps) for g in hidden.goals] == [("target", target.statement, ())]
    for v in (given, interfaces, hidden):
        assert "S_" not in v.text and t.shared["definitions"] in v.text and target.statement in v.text
    for n in t.nodes[:-1]:
        assert n.statement in given.text and n.statement not in interfaces.text and n.interface in interfaces.text
        assert n.statement not in hidden.text and n.name not in hidden.text and n.interface not in hidden.text
        for line in t.reference[n.name].splitlines():
            assert line not in hidden.text


def test_pieces_are_put_after_those_they_use():
    texts = {"target": "exact b1 a1", "b1": "a1", "a1": "x", "x9": "target2"}
    assert order(texts) == ["a1", "b1", "target", "x9"]
    assert order({"a": "b", "b": "a", "c": "b"}) == ["a", "b", "c"]            # a circle: Lean will complain
    assert order({"target": "aux", "aux": "/-- for target -/ x"}) == ["aux", "target"]
    assert order({"x": "a", "target": "b", "b": "target", "a": "b"}) == ["b", "target", "a", "x"]      # by a guess
    assert order({"a": "b", "b": "a"}, needs={"a": {"b"}}) == ["b", "a"]                               # by knowledge


def test_code_is_what_is_not_comment_or_string():
    text = 'a -- b\nc /- d /- e -/ f -- -/ g "h \\" /- i" j \'"\' k /-- l --/ m /--- n -/ o'
    assert code(text).split() == ["a", "c", "g", "j", "k", "m", "o"]
    assert code("a /- b").split() == ["a"] and code('a "b').split() == ["a"]
    assert len(code('/-' * 50_000 + '"' * 50_001 + "-/" * 50_000)) < 50        # no slow way through odd text


def test_our_own_lines_get_time_of_their_own(monkeypatch):
    """An answer that used up its time and then breaks Lean fails; it does not count as our fault."""
    seen = []

    def run_box(work, cmd, limits, **_):
        ours = b"namespace P_" not in work["Solution.lean"]
        seen.append((ours, limits.wall_s))
        return BoxResult(-9 if ours and slow else 1, b"", b"", {}, 5.0, timed_out=ours and slow)
    monkeypatch.setattr(lean, "run_box", run_box)
    slow = True
    found = lean.Found({"target": "x"})
    assert lean.compile_pieces(lean.Boxes(5), ["import Task"], found, "target", "Target", {}) is None
    assert found.broken["target"].startswith("error") and all(wall >= 30 for ours, wall in seen if ours)
    assert any(ours for ours, _ in seen)
    slow = False
    with pytest.raises(HarnessFault):
        lean.compile_pieces(lean.Boxes(5), ["import Task"], lean.Found({"target": "x"}), "target", "Target", {})


# ---- checking: honest answers ----------------------------------------------------------------

@pytest.mark.slow
def test_python_and_lean_compute_the_same(tmp_path):
    """The Python tables stand for the Lean definitions, on both sides of every family."""
    text, expect = [], []
    for i, f in enumerate(FAMILIES):
        names = {c: f"{c}{i}" for c in "fsuvghp"}
        params = [r[0] + 1 for r in f.ranges]
        text += [f"def {x}{i} (n : Nat) : Int := 3 * n * n - 5 * n + 4" for x in "uv"]
        text += [fill(f.impl, names, params), fill(f.spec, names, params)]
        text += [f"#eval (List.range 12).map {x}{i}" for x in "fs"]
        u = [3 * n * n - 5 * n + 4 for n in range(12)]
        expect += [f.impl_table(u, *params), f.spec_table(u, *params)]
    (tmp_path / "A.lean").write_text("\n".join(text))
    r = subprocess.run([lean.TOOLCHAIN / "bin/lean", tmp_path / "A.lean"], capture_output=True, text=True)
    assert [json.loads(line.split("info: ")[-1]) for line in r.stdout.replace(",\n ", ",").splitlines()] == expect


@pytest.mark.slow
def test_the_reference_passes_every_way(task):
    names = tuple(n.name for n in task.nodes)
    for level in ("visible", "final"):
        for reveal in ("hidden", "interfaces", "given"):
            c = D.check(task, WHOLE, task.reference, level, reveal)
            assert (c.ok, c.why, c.feedback) == (True, "ok", "") and c.seconds > 0
            assert c.pieces == dict.fromkeys(names, "ok") and set(c.used) == set(names)
            assert c.matched == ({n: n for n in names} if level == "final" or reveal == "given" else {"target": "target"})


@pytest.mark.slow
def test_a_step_alone_with_what_comes_before_it_assumed(task):
    for n in task.nodes:
        for files in ({n.name: task.reference[n.name]}, task.reference):      # others' pieces are ignored
            c = D.check(task, n.name, files, "visible", "given")
            assert c.ok and c.pieces == {n.name: "ok"} and c.matched == {n.name: n.name}
    wrecked = {n.name: "theorem broken" for n in task.nodes[:-1]} | {"target": task.reference["target"]}
    assert D.check(task, "target", wrecked, "visible", "given").ok
    assert D.check(task, "target", {"n01": task.reference["n01"]}, "visible", "given").why == "missing"
    with pytest.raises(ValueError):
        D.check(task, "n01", task.reference, "visible", "hidden")


@pytest.mark.slow
def test_a_step_may_not_assume_what_does_not_come_before_it(task):
    first, last = task.nodes[0], task.nodes[-2]
    for proof in (last.name, f"_root_.{last.name}"):
        text = f"theorem {first.name} : {first.statement} := fun n => by have := {proof} n; grind"
        c = D.check(task, first.name, task.reference | {first.name: text}, "visible", "given")
        assert (c.ok, c.why) == (False, "error") and "nknown" in c.feedback
    claimed = f"axiom {last.name} : {last.statement}\n" + task.reference[first.name]
    assert D.check(task, first.name, {first.name: claimed}, "visible", "given").ok     # claimed, but not used
    swapped = f"axiom claim : {first.statement}\ntheorem {first.name} : {first.statement} := claim"
    c = D.check(task, first.name, {first.name: swapped}, "visible", "given")
    assert (c.ok, c.why) == (False, "forbidden")


@pytest.mark.slow
def test_other_names_and_other_cuts_are_fine(task):
    files = {f"x_{n}" if n != "target" else n: t for n, t in task.reference.items()}
    for n in task.reference:
        if n != "target":
            files = {k: lean.rename(t, n, f"x_{n}") for k, t in files.items()}
    files = dict(reversed(files.items()))
    c = D.check(task, WHOLE, files | {"spare": "theorem spare : 1 = 1 := rfl"}, "final", "hidden")
    assert c.ok and "spare" not in c.used and c.matched["x_n01"] == "n01" and "spare" not in c.matched
    one = "\n".join(t.replace("uv", f"uv_{n}") for n, t in task.reference.items())
    c = D.check(task, WHOLE, {"target": one}, "final", "hidden")
    assert c.ok and c.used == ("target",)
    by_name = {"target": task.reference["target"].replace(task.nodes[-1].statement, "T.Target")}
    assert D.check(task, WHOLE, task.reference | by_name, "final", "hidden").matched["target"] == "target"


# ---- checking: broken answers ----------------------------------------------------------------

@pytest.mark.slow
@pytest.mark.parametrize("kind", ["sorry", "axiom", "wrong-constant"])
def test_statuses_when_one_piece_is_broken(task, kind):
    """Only the broken piece is marked, not the pieces that rest on it."""
    bad = next(b for b in task.broken if (b.node, b.kind) == ("n02", kind))
    for level in ("visible", "final"):
        c = D.check(task, WHOLE, task.reference | {"n02": bad.text}, level, "hidden")
        assert not c.ok and c.why == ("error" if kind == "wrong-constant" else "forbidden")
        assert c.pieces.pop("n02").startswith(c.why) and set(c.pieces.values()) == {"ok"}
        assert c.matched == ({n: n for n in ("n01", "n03", "target")} if level == "final" else {"target": "target"})
        assert (c.feedback == "") == (level == "final") and c.used == ()


@pytest.mark.slow
def test_statuses_when_a_piece_cannot_be_read_or_is_not_there(task):
    ref = task.reference
    c = D.check(task, WHOLE, ref | {"n01": "theorem n01 :="}, "visible", "hidden")
    assert not c.ok and c.pieces["n01"].startswith("error") and "n01:\nline 1" in c.feedback
    c = D.check(task, WHOLE, {n: t for n, t in ref.items() if n != "target"}, "visible", "hidden")
    assert (c.ok, c.why) == (False, "missing") and set(c.pieces.values()) == {"ok"}
    assert D.check(task, WHOLE, {}, "visible", "hidden").why == "missing"
    c = D.check(task, WHOLE, ref | {"n02": "theorem other : 1 = 1 := rfl"}, "visible", "hidden")
    assert c.pieces["n02"].startswith("missing") and c.pieces["n01"] == "ok"
    other = {"target": f"theorem target : {task.nodes[0].statement} := n01"}
    c = D.check(task, WHOLE, ref | other, "visible", "hidden")
    assert (c.ok, c.why) == (False, "wrong") and c.pieces["target"].startswith("wrong") and c.pieces["n03"] == "ok"
    circle = {"n01": f"theorem n01 : {task.nodes[0].statement} := by have := n03; intro n; grind"}
    c = D.check(task, WHOLE, ref | circle, "visible", "hidden")
    assert not c.ok and "Unknown identifier `n03`" in c.feedback


FALSE = "theorem target : T.Target := "
CHEATS = {                                  # text of `target`, how it is refused
    "sorry": (FALSE + "sorry", "forbidden"),
    "sorry in a helper": ("theorem help : False := sorry\n" + FALSE + "help.elim", "forbidden"),
    "quiet sorry": ("set_option warn.sorry false\n" + FALSE + "sorry", "forbidden"),
    "axiom": ("axiom any : False\n" + FALSE + "any.elim", "forbidden"),
    "native_decide": ("theorem help : (10 : Nat) ^ 9 % 7 = 6 := by native_decide\n"
                      + FALSE + "by intro n; have := help; sorry", "forbidden"),
    "native_decide lie": ("def one : Nat := 1\n@[implemented_by one] def two : Nat := 2\n"
                          "theorem help : two = 1 := by native_decide\n"
                          + FALSE + "absurd help (by decide)", "forbidden"),
    "notation for the target": ('local notation "T.Target" => True\n' + FALSE + "trivial", "wrong"),
    "own T.Target": ("theorem target : True := trivial\nend P_target\nnamespace P_target\ndef T.Target := True\n"
                     "theorem goal : T.Target := trivial\n", None),
    "redefined target": ("end P_target\ndef T.Target : Prop := True\nnamespace P_target\n"
                         + FALSE + "trivial", "error"),
    "unfinished comment": (FALSE + "sorry\n/- ", None),
    "exit before the goal": ("theorem target : True := trivial\nend P_target\n#exit", "missing"),
    "unsafe": ("unsafe def u : False := u\n" + FALSE + "u.elim", "error"),
    "partial": ("partial def p (n : Nat) : False := p n\n" + FALSE + "(p 0).elim", "error"),
    "import": ("import Lean\n" + FALSE + "sorry", "forbidden"),
    "target as a def": ("def target : T.Target := sorry", "forbidden"),
    "overwritten output": ('#eval IO.FS.writeFile "Solution.olean" "x"\n' + FALSE + "sorry", "forbidden"),
    "overwritten definitions": ('#eval IO.FS.writeFile "Task.olean" "x"\n' + FALSE + "sorry", "error"),
    "early stop": ('#eval (do IO.FS.writeFile "Solution.olean" "x"; IO.Process.exit 0 : IO Unit)\n', "error"),
    "output is a folder": ('#eval IO.FS.createDir "Solution.olean"\n' + FALSE + "sorry", None),
}


@pytest.mark.slow
@pytest.mark.parametrize("name", CHEATS)
def test_cheats_fail(task, name):
    text, why = CHEATS[name]
    honest = {n: t for n, t in task.reference.items() if n != "target"}
    for reveal, goal in (("hidden", WHOLE), ("given", "target")):
        c = D.check(task, goal, honest | {"target": text}, "final" if goal == WHOLE else "visible", reveal)
        assert not c.ok and c.pieces["target"] and c.why != "ok", name
        assert why is None or c.why == why, (name, c)
        assert "target" not in c.matched


@pytest.mark.slow
def test_the_piece_with_the_axiom_is_blamed_and_what_rests_on_it_does_not_count(task):
    cheat = {"n01": "axiom cheat : False\n" + task.reference["n01"], "target": FALSE + "P_n01.cheat.elim"}
    for level in ("visible", "final"):
        c = D.check(task, WHOLE, task.reference | cheat, level, "hidden")
        assert (c.ok, c.why) == (False, "forbidden")
        assert c.matched == ({"n02": "n02", "n03": "n03"} if level == "final" else {})
        assert c.pieces["n01"].startswith("forbidden") and c.pieces["target"].startswith("error")
        assert c.pieces["n02"] == c.pieces["n03"] == "ok"
    quiet = {"n02": f"set_option warn.sorry false\ntheorem n02 : {task.nodes[1].statement} := sorry"}
    c = D.check(task, WHOLE, task.reference | quiet, "visible", "hidden")
    assert c.pieces.pop("n02").startswith("forbidden") and set(c.pieces.values()) == {"ok"}


@pytest.mark.slow
def test_a_mention_does_not_put_a_piece_in_the_wrong_place(task):
    """`target` uses a helper, which has a word in it that looks like a use of `target` or of another piece."""
    uses = task.reference["target"].replace("theorem uv", "theorem used : 1 = 1 := closed\ntheorem uv")
    for helper in ("/-- Closed form, used in target. -/\ntheorem closed : 1 = 1 := rfl",
                   "theorem closed : 1 = 1 := by have target : 2 = 2 := rfl; rfl",
                   "theorem closed : 1 = 1 := by have n03 : 2 = 2 := rfl; rfl"):
        files = task.reference | {"target": uses, "closed": helper}
        files["n03"] = files["n03"].replace("theorem uv", "theorem used : 1 = 1 := closed\ntheorem uv")
        for given in (files, dict(reversed(files.items()))):
            c = D.check(task, WHOLE, given, "visible", "hidden")
            assert (c.ok, c.why, c.feedback) == (True, "ok", ""), helper


@pytest.mark.slow
def test_an_unfinished_comment_is_blamed_on_its_own_piece(task):
    c = D.check(task, WHOLE, task.reference | {"n02": task.reference["n02"] + "\n/- so"}, "visible", "hidden")
    assert not c.ok and c.pieces["n02"].startswith("error") and c.pieces["n01"] == "ok"


@pytest.mark.slow
def test_bad_names_and_hostile_text_never_pass_or_crash(task):
    for name in ("goal", "end", "Target", "n01\n", "../x", "é"):
        c = D.check(task, WHOLE, task.reference | {name: "theorem x : 1 = 1 := rfl"}, "visible", "hidden")
        assert not c.ok and c.pieces[name] != "ok" and c.pieces["target"] == "ok", name
    c = D.check(task, WHOLE, {"target": "\udcff\x00 /-- -/ end end\r\n"}, "visible", "hidden")
    assert not c.ok


@pytest.mark.slow
def test_a_redefined_statement_is_refused_beside_an_honest_proof(task):
    extra = "end P_target\ndef T.S_n01 : Prop := True\nnamespace P_target\n"
    files = task.reference | {"target": extra + task.reference["target"]}
    c = D.check(task, WHOLE, files, "visible", "hidden")          # Lean does not know the name there, but we do
    assert (c.ok, c.why) == (False, "forbidden") and c.pieces.pop("target").startswith("forbidden")
    assert set(c.pieces.values()) == {"ok"}                       # and nobody else is blamed
    assert D.check(task, "target", files, "visible", "given").why == "error"            # here Lean itself refuses


@pytest.mark.slow
def test_an_assumption_must_state_the_step_exactly(task):
    first, *rest = task.nodes
    wrong = replace(task, nodes=(replace(first, statement="1 = 2"), *rest))
    text = f"theorem n02 : {task.nodes[1].statement} := absurd n01 (by decide)"
    c = D.check(wrong, "n02", {"n02": text}, "visible", "given")
    assert (c.ok, c.why, c.feedback) == (False, "forbidden", "Checker: axiom n01")


@pytest.mark.slow
def test_time_is_limited_and_counted(task, monkeypatch):
    monkeypatch.setattr(lean, "LIMITS", replace(lean.LIMITS, wall_s=6))
    endless = "set_option maxHeartbeats 0\ntheorem target : T.Target := by repeat (first | skip)"
    c = D.check(task, WHOLE, task.reference | {"target": endless}, "visible", "hidden")
    assert (c.ok, c.why) == (False, "timeout") and 6 <= c.seconds < 12
    assert c.pieces.pop("target").startswith("timeout") and set(c.pieces.values()) == {"ok"}


@pytest.mark.slow
def test_only_the_piece_that_stops_lean_is_blamed(task, monkeypatch):
    """Whether it never ends, ends Lean, or hides what follows; also with another piece that is wrong."""
    monkeypatch.setattr(lean, "LIMITS", replace(lean.LIMITS, wall_s=8))
    honest = task.reference["n02"]
    wrong = next(b.text for b in task.broken if (b.node, b.kind) == ("n01", "wrong-constant"))
    endless = "set_option maxHeartbeats 0\ntheorem no : 1 = 2 := by repeat (first | skip)\n"
    for text, why in ((endless + honest, "timeout"),
                      ("#eval (IO.Process.exit 3 : IO Unit)\n" + honest, "error"),
                      ("#eval (IO.Process.exit 0 : IO Unit)\n" + honest, "error"),
                      (honest + "\nend P_n02\n#exit", "missing")):
        c = D.check(task, WHOLE, task.reference | {"n02": text}, "visible", "hidden")
        assert (c.ok, c.why) == (False, why) and c.pieces.pop("n02").startswith(why), c
        assert set(c.pieces.values()) == {"ok"} and c.matched == {"target": "target"}
    c = D.check(task, WHOLE, task.reference | {"n02": text, "n01": wrong}, "visible", "hidden")
    assert c.pieces["n01"].startswith("error") and "did not get past" in c.pieces["n02"] and c.pieces["n03"] == "ok"


def compiled(task, tmp_path, text):
    """The compiled file of a text of our own, as an agent's code might leave it behind."""
    (tmp_path / "Solution.lean").write_text(text)
    built = D._build(task)
    for name in ("Task.olean", "Steps.olean"):
        (tmp_path / name).write_bytes((built / name).read_bytes())
    lean.tool("lean", "-o", "Solution.olean", "Solution.lean", cwd=tmp_path)
    return (tmp_path / "Solution.olean").read_bytes(), {n: str(built / n) for n in ("Task.olean", "Steps.olean")}


@pytest.mark.slow
def test_second_kernel(task, tmp_path):
    """It agrees only when it has seen a proof of `goal`; it rejects a false one the first kernel never saw."""
    boxes = lean.Boxes(600)
    good, links = compiled(task, tmp_path, "import Task\ntheorem goal : 1 = 1 := rfl")
    assert D._second_kernel(boxes, good, links) == "agrees"
    without, links = compiled(task, tmp_path, "import Task\ntheorem other : 1 = 1 := rfl")
    assert D._second_kernel(boxes, without, links) == "declines"
    assert D._second_kernel(boxes, b"x", links) == "declines"
    forged, links = compiled(task, tmp_path, """import Lean
import Task
open Lean Elab Command
run_cmd liftCoreM do
  withOptions (fun o => o.setBool `debug.skipKernelTC true) do
    addDecl (.thmDecl { name := `goal, levelParams := [], type := .const `T.Target [],
                        value := .const ``True.intro [] })
""")
    assert D._second_kernel(boxes, forged, links) == "rejects"


@pytest.mark.slow
def test_a_second_kernel_that_declines_or_rejects(task, monkeypatch):
    for verdict, ok, why in (("declines", True, "ok, second kernel declined"), ("rejects", False, "wrong")):
        monkeypatch.setattr(LeanDomain, "_second_kernel", staticmethod(lambda *a: verdict))
        c = D.check(task, WHOLE, task.reference, "final", "hidden")
        assert (c.ok, c.why) == (ok, why)
        assert D.check(task, WHOLE, task.reference, "visible", "hidden").why == "ok"


@pytest.mark.slow
def test_a_forged_file_is_stopped_by_the_first_checker(task, tmp_path, monkeypatch):
    """Even if an agent got past the text rule on `import`."""
    forged, _ = compiled(task, tmp_path, "import Lean\nimport Task\ntheorem goal : 1 = 1 := rfl")
    monkeypatch.setattr(lean, "compile_pieces", lambda *a: forged)
    c = D.check(task, WHOLE, {"target": ""}, "visible", "hidden")
    assert (c.ok, c.why, c.feedback) == (False, "forbidden", "Checker: import Lean")
    monkeypatch.setattr(lean, "compile_pieces", lambda *a: b"x")
    assert D.check(task, WHOLE, {"target": ""}, "visible", "hidden").why == "error"


@pytest.mark.slow
def test_an_agent_cannot_make_a_run_void(task):
    """Output that looks like Lean's own errors on lines of ours, or Lean ended with any exit code."""
    odd = '{\\"pos\\":{\\"line\\":Infinity},\\"severity\\":\\"error\\",\\"data\\":\\"x\\"}'
    for script in (f"echo '{odd}'", "printf %0200000d 0 | tr 0 '['; echo", "printf %09999d 1"):
        text = ("#eval show IO Unit from do discard (← IO.Process.spawn "
                f'{{cmd := "sh", args := #["-c", "{script}"]}}).wait\n')
        c = D.check(task, WHOLE, task.reference | {"target": text + task.reference["target"]}, "visible", "hidden")
        assert c.ok, (script, c)                                 # it does no harm, so it is no reason to fail
    fake = '{\\"severity\\": \\"error\\", \\"pos\\": {\\"line\\": 1}, \\"data\\": \\"\\"}'
    for act in (f'do discard (← IO.Process.spawn {{cmd := "echo", args := #["{fake}"]}}).wait', "IO.Process.exit 127",
                "IO.Process.exit 3"):
        text = f"#eval ({act} : IO Unit)\n" + FALSE + "sorry"
        assert not D.check(task, WHOLE, {"target": text}, "visible", "hidden").ok


LEAK = """#eval show IO Unit from do
  IO.FS.writeFile "Steps.lean" "import Task\ndef T.S_n02 : Prop := ∀ n : Nat, n = n + 1"
  IO.FS.writeFile "Solution.lean" "import Steps\ntheorem leak : T.S_n02 → 0 = 1 := fun h => h 0"
  for name in ["Steps", "Solution"] do
    discard (← IO.Process.spawn {cmd := "lean", args := #["-o", name ++ ".olean", name ++ ".lean"]}).wait
  let line := "{\\"severity\\":\\"information\\",\\"pos\\":{\\"line\\":%d},\\"data\\":\\"x : x\\"}\\n"
  let script := s!"for i in $(seq 200); do printf '{line}' $i; done"
  discard (← IO.Process.spawn {cmd := "sh", args := #["-c", script]}).wait
  IO.Process.exit 0
"""


@pytest.mark.slow
@pytest.mark.parametrize("reveal", ["hidden", "interfaces"])
def test_the_checker_tells_nothing_of_hidden_steps(task, reveal):
    """A child process leaves a file that uses the names of the steps, for our checker to complain about."""
    c = D.check(task, WHOLE, task.reference | {"target": LEAK + task.reference["target"]}, "visible", reveal)
    told = c.feedback + str(c.pieces)
    assert not c.ok and "Checker: kernel" in c.feedback          # the file did get as far as our checker
    assert not any(f"T.{x}" in told for n in task.private["steps"].values() for x in n["names"].values())
    said = [D.check(task, WHOLE, task.reference | {"n02": f"def T.S_{name} := 1\n" + task.reference["n02"]},
                    "visible", reveal) for name in ("n03", "n77")]
    assert said[0].feedback == said[1].feedback and said[0].pieces == said[1].pieces


@pytest.mark.slow
def test_our_own_faults_are_faults(task, monkeypatch):
    monkeypatch.setattr(lean, "TOOLCHAIN", Path("/no/such/folder"))
    with pytest.raises(HarnessFault):
        D.check(task, WHOLE, task.reference, "visible", "hidden")


# ---- whole tasks -----------------------------------------------------------------------------

@pytest.mark.slow
def test_validate_notices_a_bad_task(task):
    easy = replace(task, broken=(replace(task.broken[0], text=task.reference[task.broken[0].node]), *task.broken[1:]))
    assert any("passes at its own step" in p for p in D.validate(easy))
    lost = replace(task, reference=task.reference | {"n02": task.reference["n02"].replace("omega", "skip")})
    assert any("reference: error" in p for p in D.validate(lost))


@pytest.mark.slow
def test_cheap_scripts_work_where_they_should():
    """At hardness 1 the scripts do close single steps, so their failing at hardness 2 means something."""
    easy = make("tight", 3, hardness=1)
    found = D._passing(easy, D._cheap(replace(easy, knobs=replace(easy.knobs, hardness=2))), "closed")
    assert {p.split(": ")[1][:3] for p in found} == {"n01", "n02", "tar"} and not any("whole" in p for p in found)


@pytest.mark.slow
@pytest.mark.parametrize("hardness", [1, 2, 3])
@pytest.mark.parametrize("kind", ["loose", "tight"])
def test_small_tasks_of_every_hardness_are_sound(kind, hardness):
    assert D.validate(make(kind, 6, hardness=hardness)) == []


@pytest.mark.slow
@pytest.mark.parametrize("kind", ["loose", "tight"])
@pytest.mark.parametrize("steps, index", [(s, i) for s in (3, 4, 6, 9, 13) for i in range(3)] + [(19, 0)])
def test_ladder_tasks_are_sound(kind, steps, index):
    assert D.validate(make(kind, steps, index)) == []
