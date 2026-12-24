"""The table of attacks: what it prints, and when it fails."""
import sys
import types

import pytest

from orchbench.__main__ import main
from orchbench.attack.table import Case


def crash():
    raise SystemExit("inside\nthe checker")


@pytest.mark.parametrize("cases, code, words", [
    ([Case("code", "a cheat", "wrong", lambda: "wrong"), Case("code", "honest", "ok", lambda: "ok")], 0, "2 cases, 0 not"),
    ([Case("code", "a cheat", "wrong", lambda: "ok"), Case("code", "honest", "ok", lambda: "ok")], 1, "MISMATCH"),
    ([Case("code", "a crash", "wrong", crash)], 1, "got: SystemExit: inside the checker"),
    ([Case("code", "a crash", "SystemExit: inside the checker", crash)], 0, "as expected"),
    ([], 1, "0 cases")])
def test_one_mismatch_fails_the_run(monkeypatch, capsys, cases, code, words):
    area = types.ModuleType("orchbench.attack.code")
    area.cases = lambda: cases
    monkeypatch.setitem(sys.modules, area.__name__, area)
    assert main(["attack", "--area", "code"]) == code
    assert words in capsys.readouterr().out
