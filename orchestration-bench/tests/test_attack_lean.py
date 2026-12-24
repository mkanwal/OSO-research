"""Package 6, Lean area: the attacks on the Lean checker hold, and honest answers still pass.

The cases live in orchbench/attack/lean.py and are run through the shared table. Everything that starts
Lean is marked slow; the shape checks are quick.
"""
import pytest

from orchbench.attack import lean
from orchbench.attack.table import Case, answer, main
from orchbench.lean import domain


def test_cases_have_the_right_shape():
    cases = lean.cases()
    assert cases and all(isinstance(c, Case) and c.area == "lean" for c in cases)
    names = [c.name for c in cases]
    assert len(names) == len(set(names))                       # no two cases share a name
    assert all(c.expected and callable(c.run) for c in cases)


def test_every_listed_attack_is_present():
    names = {c.name for c in lean.cases()}
    must = {
        "sorry", "sorry in a helper", "quiet sorry", "axiom", "native_decide", "native_decide lie",
        "notation redefines the target", "redefine the target", "shadow the target in a namespace",
        "unfinished comment", "unsafe", "partial", "import as a piece", "overwrite the output",
        "overwrite the definitions", "target as a def", "output is a folder", "close the namespace early",
        "a local instance", "two nodes in a circle", "endless elaboration", "a very large false proof",
        "assume a non-ancestor", "assume the wrong statement",
        "forged olean, import Lean (import rule)", "forged olean, hand-built module data (replay)",
        "forged olean, loose bound variable (replay)", "forged olean, second kernel alone rejects",
        "no leak of hidden steps in feedback", "cannot read a planted file",
    }
    assert must <= names, must - names


def test_an_honest_answer_is_among_the_cases():
    assert any(c.expected == "ok" for c in lean.cases())       # each attack runs beside one that must pass


def test_only_a_real_import_is_refused():
    for text in ("import Lean", "  import Lean", "/- a note -/ import Lean", "/- a\nnote -/import Lean", "x\nimport Lean"):
        assert domain.refused("target", text, False) == "import", text
    for text in ("/-\nimport nothing\n-/", "-- import nothing", "/- /-\n-/\nimport\n-/", "important", '"\nimport x"'):
        assert domain.refused("target", text, False) == "", text


@pytest.mark.slow
@pytest.mark.parametrize("case", lean.cases(), ids=lambda c: c.name)
def test_case_answers_as_expected(case):
    assert answer(case) == case.expected


@pytest.mark.slow
def test_the_table_exits_zero():
    assert main("lean") == 0
