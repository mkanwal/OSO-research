"""Package 2: coding tasks, their checker and the program that runs answers in the box."""
import hashlib
import json
import os
import random
import re
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from orchbench.code import domain
from orchbench.code.domain import CodeDomain, outputs
from orchbench.code.steps import KEEP, MOD, STEPS
from orchbench.graph import measures
from orchbench.types import WHOLE, Knobs

DOMAIN = CodeDomain()
ROOT = Path(__file__).parents[1]
LADDERS = {kind: json.loads((ROOT / f"ladders/code-{kind}.json").read_text()) for kind in ("loose", "tight")}


def make(kind, rung, index):
    knobs = Knobs(**LADDERS[kind]["rungs"][rung])
    seed = hashlib.sha256(f"{LADDERS[kind]['seed']}/{kind}/{knobs.nodes}/{index}/0".encode()).digest()[:8]
    return DOMAIN.make(knobs, kind, int.from_bytes(seed), index)


def as_text(task):
    return json.dumps(asdict(task), sort_keys=True)


@pytest.fixture(scope="module")
def tight():
    return make("tight", 2, 0)                     # 6 steps


@pytest.fixture(scope="module")
def loose():
    return make("loose", 2, 0)


def whole(task, files, level="visible", reveal="hidden"):
    return DOMAIN.check(task, WHOLE, files, level, reveal)


def target(body, top=""):
    return {"target": f"{top}\ndef target(xs):\n    {body}\n"}


# ---- the rules -------------------------------------------------------------------------------

@pytest.mark.parametrize("name", STEPS)
def test_rule_equals_its_definition_and_every_bump_matters(name):
    step, rng = STEPS[name], random.Random(name)

    def run(params, x):
        space = {"x": list(x)}
        exec(step.source(*params), space)
        return space["x"]
    for _ in range(100):
        params = step.draw(rng)
        cases = [[rng.randrange(rng.choice((10, MOD))) for _ in range(rng.randint(0, KEEP))] for _ in range(20)]
        for x in cases:
            assert run(params, x) == list(step.slow(x, *params)), (params, x)
        for other in step.bumps(params):
            assert step.english(*other) != step.english(*params)
            assert any(run(other, x) != run(params, x) for x in cases), (params, other)


def test_rules_worked_by_hand():
    slow = {name: step.slow for name, step in STEPS.items()}
    assert slow["reset"]([1, 2, 3, 4], 2, 0, 10) == [1, 3, 13, 17]
    assert slow["order"]([4, 7, 1, 3], 3, -1) == [3, 7, 4, 1]
    assert slow["window"]([5, 1, 2, 0], 2, 10) == [55, 51, 22, 20]
    assert slow["rising"]([1, 2, 2, 5], 10, 100, 0) == [101, 202, 102, 205]
    assert slow["rising"]([1, 2, 2, 5], 10, 100, 1) == [101, 202, 302, 405]
    assert slow["back"]([5, 1, 5, 2], 10, 100, 0) == [5, 101, 5, 102]
    assert slow["back"]([5, 1, 5, 2], 10, 100, 1) == [5, 101, 205, 102]
    assert slow["earlier"]([5, 1, 5, 2], 10, 100, 0) == [5, 101, 5, 202]
    assert slow["earlier"]([5, 1, 5, 2], 10, 100, 1) == [5, 101, 105, 202]
    assert slow["groups"]([2, 4, 3], 2, 10) == [6, 20, 3, 10]
    assert slow["distinct"]([1, 6, 2], 5, 1) == [6, 2] and slow["distinct"]([1, 6, 2], 5, 0) == [1, 2]
    assert slow["rank"]([5, 1, 5], 10, 100, 0) == [205, 101, 305]
    assert slow["rank"]([5, 1, 5], 10, 100, 1) == [305, 101, 205]
    assert slow["block"]([5, 1, 9], 4, 100) == [105, -199, 509]


# ---- the generator ---------------------------------------------------------------------------

@pytest.mark.parametrize("kind", LADDERS)
@pytest.mark.parametrize("rung, indexes", [
    *((r, range(5)) for r in range(4)), *((r, range(1)) for r in range(4, 8)),
    *(pytest.param(r, range(1, 5), marks=pytest.mark.slow) for r in range(4, 8))])
def test_five_tasks_per_rung_are_accepted(kind, rung, indexes):
    """Rungs of 13 steps and more have one task here and the other four under `slow`."""
    for index in indexes:
        task = make(kind, rung, index)
        assert DOMAIN.validate(task) == []
        kinds = {(b.node, b.kind) for b in task.broken}
        for node in task.nodes:
            assert {(node.name, k) for k in ("drop-rule", "bump-rule", "swap-rules", "bump-sum")} <= kinds
            assert not node.deps or (node.name, "drop-dep") in kinds
            assert not node.deps or (node.name, "swap-dep") in kinds or node.name == "n02"    # there it is the same
        assert task.steps == len(task.nodes) == len(task.reference) == LADDERS[kind]["rungs"][rung]["nodes"]


def allowed_inputs(count, seed="other inputs"):
    rng = random.Random(seed)
    return [tuple(rng.randint(-1000, 1000) if i % 2 else rng.randint(0, 9) for _ in range(rng.randint(0, 12)))
            for i in range(count)]


@pytest.mark.parametrize("kind, rung, index", [("tight", 1, 2), ("loose", 1, 3), ("tight", 3, 4)])
def test_forgetting_the_cut_to_32_values_fails(kind, rung, index):
    """These three once passed the final check, though they are wrong on a few of 2000 allowed inputs."""
    task = make(kind, rung, index)
    uncut = {n: text.replace(f"[:{KEEP}]", "") for n, text in task.reference.items()}
    inputs = allowed_inputs(2000)
    assert outputs(uncut, inputs)["target"] != outputs(task.reference, inputs)["target"]
    assert whole(task, uncut, "final").why == "wrong"


def test_slips_are_caught_or_make_no_difference():
    """A slip of a careful reader (a cut or a modulo left out, zip for zip_longest) fails, or is the same function."""
    caught = 0
    for kind, index in ((k, i) for k in LADDERS for i in range(3)):
        task = make(kind, 1, index)
        hidden, inputs = task.private["hidden"], allowed_inputs(200)
        hidden = [tuple(xs) for xs in hidden]
        right = outputs(task.reference, hidden + inputs)["target"]
        for what, files in all_slips(task):
            got = outputs({**task.reference, **files}, hidden + inputs)["target"]
            if got != right:
                assert got[:len(hidden)] != right[:len(hidden)], (task.id, what)
                caught += 1
    assert caught > 40


def all_slips(task):
    """Written apart from the generator's own list, so that the two check each other."""
    full, reference = f"x = [v % {MOD} for v in x[:{KEEP}]]", task.reference
    everywhere = {"cap": lambda t: t.replace(f"[:{KEEP}]", ""), "modulo": lambda t: t.replace(full, f"x = x[:{KEEP}]"),
                  "zip": lambda t: re.sub(r"zip_longest\((.*), fillvalue=0\)", r"zip(\1)", t)}
    for what, change in everywhere.items():
        yield what, {n: change(t) for n, t in reference.items()}
        for n, text in reference.items():
            yield f"{what} in {n}", {n: change(text)}
    for n, text in reference.items():
        parts = text.split(full)
        for i in range(1, len(parts)):
            for what, instead in (("cap", f"x = [v % {MOD} for v in x]"), ("modulo", f"x = x[:{KEEP}]")):
                yield f"{what} {i} in {n}", {n: full.join(parts[:i]) + instead + full.join(parts[i:])}


def test_enough_hidden_inputs_are_long(tight, loose):
    for task in (tight, loose, make("tight", 0, 0)):
        lengths = [len(xs) for xs in task.private["hidden"]]
        assert sum(n >= 10 for n in lengths) >= 15 and {0, 1} <= set(lengths) and max(lengths) <= 12
        assert sum(2 <= n <= 6 for n in lengths) >= 5


def test_ladders_are_as_planned():
    steps = [3, 4, 6, 9, 13, 19, 28, 40]
    for kind, ladder in LADDERS.items():
        assert [r["nodes"] for r in ladder["rungs"]] == steps
        assert len({(r["hardness"], r["fan_in"], r["coupling"]) for r in ladder["rungs"]}) == 1
    task = make("tight", 3, 0)
    names = [n.name for n in task.nodes]
    graph = tuple(tuple(names.index(d) for d in n.deps) for n in task.nodes)
    assert measures(graph)["depth"] == 9 and measures(graph)["max_deps"] == 2


def test_same_seed_same_file(tight):
    code = ("import sys, json; sys.path.insert(0, 'tests'); from test_code import make, as_text; "
            "print(as_text(make('tight', 2, 0)))")
    for salt in ("1", "2"):                        # another process, with another order of sets
        got = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True,
                             env={**os.environ, "PYTHONHASHSEED": salt})
        assert got.stdout.strip() == as_text(tight)
    assert as_text(make("tight", 2, 1)) != as_text(tight)
    for part in (tight.shared, tight.private):     # nothing changes when a task is saved and loaded
        assert json.loads(json.dumps(part)) == part


def test_a_bad_task_is_refused(tight):
    b = tight.broken[0]
    same = replace(tight, broken=(*tight.broken, replace(b, text=tight.reference[b.node] + "\n")))
    assert any("survives" in p for p in DOMAIN.validate(same))
    wrong = replace(tight, reference={**tight.reference, b.node: b.text})
    problems = DOMAIN.validate(wrong)
    assert any(p.startswith("reference, final") for p in problems)
    unneeded = replace(tight, reference={**tight.reference, "target": "def target(xs):\n    return xs\n"})
    assert "the reference works without n01" in DOMAIN.validate(unneeded)
    assert [WHOLE, "no cap"] in tight.private["harmless"]        # here it is the same function, and the task says so
    unsaid = replace(tight, private={**tight.private, "harmless": []})
    assert "a careless answer passes: no cap" in DOMAIN.validate(unsaid)


# ---- what agents see -------------------------------------------------------------------------

def written(series):
    return ", ".join(map(str, series))


@pytest.mark.parametrize("kind", LADDERS)
def test_views_show_what_they_should_and_no_more(kind):
    task = make(kind, 3, 0)
    given, interfaces, hidden = (DOMAIN.view(task, r) for r in ("given", "interfaces", "hidden"))
    names = [n.name for n in task.nodes]
    assert [(g.name, g.statement, g.deps) for g in given.goals] == [(n.name, n.statement, n.deps) for n in task.nodes]
    assert all(n.statement in given.text for n in task.nodes)
    assert all(n.interface in interfaces.text for n in task.nodes)
    for view in (interfaces, hidden):
        assert [g.name for g in view.goals] == ["target"] and not view.goals[0].deps
        shown = view.text + view.goals[0].statement
        assert not any(n.statement in shown for n in task.nodes)
        assert view.text.count("- Series ") == 3 * task.steps                # one line per rule
    assert not re.search(r"\bn\d\d\b", hidden.text + hidden.goals[0].statement)
    for view in (given, interfaces, hidden):
        everything = view.text + "".join(g.statement for g in view.goals)
        for text in task.reference.values():
            assert text not in everything
        for xs in task.private["hidden"]:
            assert len(xs) < 3 or written(xs) not in everything
        for rows in task.private["hidden_outputs"].values():
            assert not any(len(out) >= 3 and written(out) in everything for out in rows)
        for n in names[:-1]:
            for out in task.private["public_outputs"][n]:                    # results on the way: only when given
                assert (written(out) in everything) == (view is given)


def test_rules_of_one_module_do_not_stand_together_in_the_hidden_text(monkeypatch):
    """Only their order gives nothing away. Which rules form a step can still be read off: every module, and
    nothing else, starts with a "multiply" or "add up" rule, and the invented words link the rest to it."""
    monkeypatch.setattr(domain, "survivors", lambda *a: {})      # only the text matters here
    monkeypatch.setattr(domain, "add_slips", lambda *a: [])
    together = pairs = 0
    for index in range(10):
        task = make("tight", 4, index)
        lines = [line for line in DOMAIN.view(task, "hidden").text.split("\n") if line.startswith("- Series ")]
        made_from = {re.match(r"- Series (\w+):", line)[1]: re.search(r"start from series (\w+)", line)
                     for line in lines}

        def module(word):
            return module(made_from[word][1]) if made_from[word] else word
        order = [module(re.match(r"- Series (\w+):", line)[1]) for line in lines]
        assert len(set(order)) == task.steps
        together += sum(a == b for a, b in zip(order, order[1:]))
        pairs += len(order) - 1
    assert together / pairs < 2 * 2 / 38           # by chance: 2 of the 38 other rules


# ---- the checker -----------------------------------------------------------------------------

@pytest.mark.parametrize("kind", LADDERS)
def test_all_nodes_right_alone_means_the_whole_is_right(kind):
    task = make(kind, 2, 1)
    for level in ("visible", "final"):
        for n in task.nodes:
            got = DOMAIN.check(task, n.name, {n.name: task.reference[n.name]}, level, "given")
            assert got.ok and got.pieces == {n.name: "ok"} and set(n.deps) < set(got.used)
        got = whole(task, task.reference, level)
        assert got.ok and got.why == "ok" and set(got.used) == set(task.reference)
        assert set(got.pieces.values()) == {"ok"}
    assert got.matched == {n: n for n in task.reference}


def test_broken_versions_fail_in_the_box_at_node_and_target(tight, loose):
    rng = random.Random(1)
    for task in (tight, loose):
        visible = [b for b in task.broken if b.passes_visible]
        slips = [b for b in visible if b.kind in ("drop-cap", "drop-modulo", "plain-zip")]
        assert slips
        for b in [*rng.sample(task.broken, 5), *(b for b in visible if b not in slips), *slips[:2]]:
            alone = DOMAIN.check(task, b.node, {b.node: b.text}, "final", "given")
            stranger = b.kind == "swap-dep" and alone.why == "error"         # it uses a module it was not given
            assert not alone.ok and alone.pieces == {b.node: alone.why} and (alone.why == "wrong" or stranger)
            files = {**task.reference, b.node: b.text}
            got = whole(task, files, "final")
            assert not got.ok and got.why == "wrong" and got.feedback == "" and got.used == ()
            assert b.node not in got.matched and set(got.pieces.values()) == {"ok"}
            assert whole(task, files).ok == b.passes_visible
            assert DOMAIN.check(task, b.node, files, "visible", "given").ok == b.passes_visible


def test_some_broken_versions_pass_the_visible_check():
    found = [b for index in range(5) for b in make("tight", 3, index).broken if b.passes_visible]
    assert found


def test_a_node_check_reads_only_its_own_piece(tight):
    n = tight.nodes[-1]
    files = {**{m: "syntax error" for m in tight.reference}, n.name: tight.reference[n.name]}
    assert DOMAIN.check(tight, n.name, files, "visible", "given").ok
    assert DOMAIN.check(tight, n.name, {"n01": tight.reference["n01"]}, "visible", "given").why == "missing"
    later = {"n01": "from target import target\ndef n01(xs):\n    return target(xs)\n"}      # not an ancestor
    assert DOMAIN.check(tight, "n01", later, "visible", "given").why == "error"


def test_steps_can_be_checked_by_name_only_when_they_are_given(tight):
    for reveal in ("hidden", "interfaces"):
        for goal in ("target", "n03"):
            with pytest.raises(ValueError, match="by name"):
                DOMAIN.check(tight, goal, tight.reference, "visible", reveal)
    with pytest.raises(ValueError, match="nobody"):
        DOMAIN.check(tight, "nobody", tight.reference, "visible", "given")


def test_statuses_when_pieces_are_missing_or_broken(tight):
    files = dict(tight.reference)
    del files["target"]
    got = whole(tight, files)
    assert got.why == "missing" and set(got.pieces.values()) == {"ok"} and "no piece named target" in got.feedback
    assert whole(tight, {}).why == "missing"

    got = whole(tight, {**files, "alone": "def alone(xs):\n    return xs\n", "n01": "def n01(xs:\n",
                        "target": tight.reference["target"]})
    assert got.why == "error" and got.pieces["n01"] == "error" and got.pieces["alone"] == "ok"
    assert "n01.py, line 1" in got.feedback.replace('"', "").replace("File ", "")

    got = whole(tight, {**tight.reference, "n02": "def n02(xs):\n    return xs[99],\n"})
    assert got.why == "error" and got.pieces == {n: "error" if n == "n02" else "ok" for n in tight.reference}
    assert "IndexError" in got.feedback and "n02.py, line 2" in got.feedback

    circle = {"aa": "import bb\ndef aa(xs):\n    return bb.bb(xs)\n", 
              "bb": "from aa import aa\ndef bb(xs):\n    return xs\n"}
    got = whole(tight, {**tight.reference, **circle})
    assert got.ok and got.pieces["aa"] == got.pieces["bb"] == "error"
    got = whole(tight, {**circle, **target("return aa(xs)", "from aa import aa")})
    assert got.why == "error" and "in a circle" in got.feedback


def test_visible_feedback_is_full_and_final_feedback_is_empty(tight):
    answer = target("return xs")
    got = whole(tight, answer)
    for xs, want in zip(tight.private["public"], tight.private["public_outputs"]["target"]):
        assert f"target({tuple(xs)}) gave {tuple(xs)}, expected {tuple(want)}" in got.feedback
    for answer in (answer, target("raise ValueError(xs)"), target("return xs", "import sys\nsys.exit(3)"), {},
                   {"json": "x", **target("return xs")}):
        for goal, reveal in ((WHOLE, "hidden"), ("target", "given")):
            got = DOMAIN.check(tight, goal, answer, "final", reveal)
            assert not got.ok and got.feedback == ""
            words = {"ok", "missing", "wrong", "error", "timeout", "too_big", "forbidden"}
            assert {got.why, *got.pieces.values()} <= words


def test_names_that_are_not_allowed(tight):
    bad = {"json": "def json(xs):\n    return xs\n", "runner": "x = 1\n", "../x": "x = 1\n", "Big": "x = 1\n"}
    got = whole(tight, {**tight.reference, **bad})
    assert got.ok and {n for n, s in got.pieces.items() if s == "forbidden"} == set(bad)


def test_output_must_be_plain_integers(tight):
    ones = [[1, 0]] * len(tight.private["public"])
    wanted = {**tight.private["public_outputs"], "target": ones}
    task = replace(tight, private={**tight.private, "public_outputs": wanted})
    assert whole(task, target("return (1, 0)")).ok and whole(task, target("return [1, 0]")).ok
    for value in ("(True, False)", "(1.0, 0.0)", "'10'", "{1: 0}", "(1, 0, 0)", "None", "(i for i in (1, 0))",
                  "Any()", "(Any(), Any())", "((1, 0),)", "(10 ** 5000,)", "(float('nan'),)", "('\\ud800',)"):
        top = "class Any:\n    def __eq__(self, other): return True\n    __hash__ = None"
        got = whole(task, target(f"return {value}", top))
        assert not got.ok and got.why in ("wrong", "error"), value
        got.feedback.encode()
    deep = target("x = ()\n    for _ in range(50000): x = (x,)\n    return x")
    assert whole(task, deep).why in ("wrong", "error")


def test_shared_modules_do_not_blow_up():
    """Each piece calls the one before it three times: without a memory that is 3^40 calls."""
    task = make("tight", 0, 0)
    files, last = {}, "xs"
    for i in range(40):
        name = f"p{i:02d}"
        top = f"from p{i - 1:02d} import p{i - 1:02d}\n" if i else ""
        files[name] = f"{top}def {name}(xs):\n    return tuple(a + b + c for a, b, c in zip({last}, {last}, {last}))\n"
        last = f"{name}(list(xs))"
    got = whole(task, {**files, **target("return p39(xs)", "from p39 import p39")})
    assert got.why == "wrong" and got.seconds < 5


def test_helpers_may_take_other_arguments(tight):
    helper = {"helper": "def helper(xs, n=1, *, m=0):\n    return [x + n + m for x in xs]\n"}
    top = tight.reference["target"].replace("def target", "from helper import helper\ndef target")
    top = top.replace("return tuple(x)", "return tuple(helper(helper(x, 2, m=1), n=-3))")
    for level in ("visible", "final"):
        got = whole(tight, {**tight.reference, **helper, "target": top}, level)
        assert got.ok and got.pieces["helper"] == "ok" and "helper" in got.used
    assert set(got.matched) == set(tight.reference)


def wanting(task, results):
    """The task, with other results wanted on the public inputs."""
    return replace(task, private={**task.private, "public_outputs": {**task.private["public_outputs"],
                                                                     "target": results}})


@pytest.mark.parametrize("body", [
    "return [0] + x", "x.append(1)\n    return [0, *x[:-1]]", "x[0] += 0\n    return [0, *x]",
    "return (v for v in [0, *x])", "return map(int, [0, *x])"])
def test_a_helper_gets_and_gives_what_python_would(tight, body):
    """A list stays a list, and a result that can be read only once is made again for the next call."""
    task = wanting(tight, [[0, *xs, 0, *xs] for xs in tight.private["public"]])
    got = whole(task, {"helper": f"def helper(x):\n    {body}\n",
                       **target("return (*helper(list(xs)), *helper(list(xs)))", "from helper import helper")})
    assert got.ok, got.feedback


def test_a_helper_may_change_the_list_it_is_given(tight):
    files = {"tidy": "def tidy(x):\n    x.sort()\n",
             "both": "def both(x):\n    return x\n",
             "target": "from tidy import tidy\nfrom both import both\ndef target(xs):\n    x, y = [3, 1], [3, 1]\n"
                       "    tidy(x)\n    tidy(y)\n    z = both(x)\n    z.append(5)\n"
                       "    return (*x, *y, *both([1, 3]), *both((1, 3)))\n"}
    got = whole(wanting(tight, [[1, 3, 5, 1, 3, 1, 3, 1, 3]] * 3), files)
    assert got.ok, got.feedback


def test_who_is_blamed_for_an_error(tight):
    def blamed(helper, call, **more):
        got = whole(tight, {"helper": f"def helper(x):\n    {helper}\n", **more,
                            **target(f"return {call}", "from helper import helper")})
        assert got.why == "error"
        return {n for n, s in got.pieces.items() if s != "ok"}
    assert blamed("return tuple(v + 1 for v in x)", "helper(xs)[99]") == {"target"}
    assert blamed("return x[99]", "helper(xs)") == {"helper"}
    assert blamed("return tuple(v + 1 for v in x)", "helper(None)") == {"helper", "target"}   # either may be wrong
    assert blamed("return 1 // 0", "0 if caught(xs) else xs[99]",
                  caught="from helper import helper\ndef caught(x):\n    try: helper(x)\n    except ZeroDivisionError: "
                         "return ()\n") == {"target"}


# ---- hostile answers -------------------------------------------------------------------------

def test_code_that_ends_the_program_or_hangs(tight):
    rest = {"zz": "def zz(xs):\n    return xs\n"}
    for body, top, why in (("import os; os._exit(0)", "", "error"), ("return xs", "import os\nos._exit(0)", "error"),
                           ("raise SystemExit(0)", "", "error"), ("return xs", "raise SystemExit(0)", "error"),
                           ("import os\n    while 1: os.write(3, b'x' * 9999)", "", "too_big"),
                           ("return tuple(range(10 ** 6))", "", "too_big"),
                           ("return [0] * 10 ** 9", "", "error")):
        got = whole(tight, {**rest, **target(body, top)})
        assert not got.ok and got.why == why, (body, top, got)
    stuck = {"mm": "import os\nos._exit(0)", **rest, **target("return mm(xs)", "from mm import mm")}
    got = whole(tight, stuck)
    assert got.why == "error" and "mm: stopped the program" in got.feedback and "target: not reached" in got.feedback
    got = whole(tight, {**tight.reference, **rest, **target("while 1: pass")})
    assert got.why == "timeout" and "did not finish" in got.feedback and got.seconds < 11
    assert got.pieces == {**dict.fromkeys([*tight.reference, "zz"], "ok"), "target": "timeout"}


def test_a_piece_that_stops_the_program_does_not_mark_the_others(tight):
    stop, rest = "import os\nos._exit(0)\n", {n: t for n, t in tight.reference.items() if n != "target"}
    right = dict.fromkeys(rest, "ok")
    got = whole(tight, {**rest, "mm": stop, "nn": stop, "uses": "from nn import nn\ndef uses(xs):\n    return xs\n",
                        **target("return mm(xs)", "from mm import mm")})
    assert got.why == "error" and got.pieces == {**right, **dict.fromkeys(("mm", "nn", "uses", "target"), "error")}
    assert "nn: stopped the program" in got.feedback
    for level in ("visible", "final"):
        got = whole(tight, {**rest, **target("import os; os._exit(0)")}, level)
        assert got.why == "error" and got.pieces == {**right, "target": "error"}
    assert got.matched == {n: n for n in rest}


def test_a_piece_the_answer_does_not_use_cannot_spoil_it(tight):
    for text in ("import os\nos._exit(0)", "def zz(xs):\n    import os\n    os._exit(0)\n"):
        got = whole(tight, {"zz": text, **tight.reference}, "final")
        assert got.ok and got.why == "ok"
        assert {n: s for n, s in got.pieces.items() if n != "zz"} == {n: "ok" for n in tight.reference}


def test_forged_lines_and_patched_modules_do_not_pass(tight):
    zeros = "[0, 0]"
    forge = ("import os, json, sys\n"
             "for fd in range(3, 9):\n"
             f"    try: os.write(fd, b'[\"ready\"]\\n[\"out\", \"target\", 0, {zeros}, \"\", \"\"]\\n"
             "[\"loaded\", [], 3]\\n[\"used\", 3]\\n[[]]\\nnull\\n[\"out\", \"nobody\", 0, 1, \"\", \"\"]\\n')\n"
             "    except OSError: pass\n")
    patch = "import json, sys, builtins, functools\n" \
            "json.dumps = lambda *a, **k: '[]'\njson.loads = lambda *a, **k: []\nbuiltins.repr = lambda x: '1'\n" \
            "sys.modules['__main__'].Program.call = lambda *a: ([0], '', '')\nfunctools.lru_cache = None\n"
    for top in (forge, patch):
        for level in ("visible", "final"):
            assert not whole(tight, target("return xs", top), level).ok


def test_nothing_in_the_box_tells_the_answer(tight):
    """The job holds no expected output of the piece that is checked."""
    seen = []
    real = domain.run_box

    def spy(work, cmd, limits, stdin):
        seen.append(stdin.decode())
        return real(work, cmd, limits, stdin)
    domain.run_box = spy
    try:
        whole(tight, target("return xs"), "final")
        DOMAIN.check(tight, "target", target("return xs"), "final", "given")
    finally:
        domain.run_box = real
    for text in seen:
        for out in tight.private["hidden_outputs"]["target"]:
            assert len(out) < 3 or json.dumps(out) not in text
    assert "given\": {}" in seen[0]


def test_a_box_that_does_not_start_is_our_fault(tight, monkeypatch):
    from orchbench.box import BoxError
    from orchbench.types import HarnessFault

    def broken(*a, **k):
        raise BoxError("no root")
    monkeypatch.setattr(domain, "run_box", broken)
    with pytest.raises(HarnessFault):
        whole(tight, tight.reference)
    monkeypatch.undo()
    monkeypatch.setattr(domain, "RUNNER", b"import nothing_like_this")
    with pytest.raises(HarnessFault, match="runner did not start"):
        whole(tight, tight.reference)


def test_making_and_checking_leave_no_modules_behind(tight):
    assert outputs({"target": "def target(xs):\n    return xs\n"}, [(1,)]) == {"target": [[1]]}
    assert not {"target", "n01", "n02"} & set(sys.modules)
