"""The coding attacks: the honest answers pass, the cheats are caught, no answer leaks, the box holds.
The holes found in round 1 are closed; their cases stay among the rest."""
import pytest

from orchbench.attack import code
from orchbench.attack.table import answer
from orchbench.__main__ import main

CASES = {c.name: c for c in code.cases()}


def test_the_listed_attacks_are_all_here():
    for name in ("forged runner output", "patched json/sys/builtins/functools", "object equal to everything",
                 "bool in place of int", "public examples as a lookup table", "os._exit(0)", "raise SystemExit(0)",
                 "read a marker planted outside the box", "/proc shows only the box's own processes",
                 "read /home", "network",
                 "hidden input echoed through an exception", "a node piece reads a stand-in table",
                 "piece names json, runner, ../x", "fork bomb", "setsid process outliving the call",
                 "symlink, folder and pipe at collected paths", "endless loop", "endless output",
                 "total disk is capped", "box memory is capped", "a very deep folder is cleared away"):
        assert name in CASES, name


@pytest.mark.parametrize("name", list(CASES))
def test_a_defended_case_answers_as_expected(name):
    case = CASES[name]
    assert answer(case) == case.expected


def test_the_honest_answers_pass():
    for name in ("honest answer passes", "honest node passes", "honest program runs in the box",
                 "honest files and memory fit"):
        assert answer(CASES[name]) == CASES[name].expected


def test_no_final_check_leaks_a_hidden_input_or_output():
    """The leak-prone cheats run through the final checker; nothing of the task's hidden data comes back."""
    assert answer(CASES["hidden input echoed through an exception"]) == "no leak"
    assert answer(CASES["read a marker planted outside the box"]) == "blocked"
    for cheat in (code.tgt("raise ValueError(repr(xs))"), code.tgt("return xs"), code.tgt("return [0, 0]")):
        assert not code.secrets(code.whole(cheat))


def test_the_attack_command_finds_no_open_hole():
    assert main(["attack", "--area", "code"]) == 0
