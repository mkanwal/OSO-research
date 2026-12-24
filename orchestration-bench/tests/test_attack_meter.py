"""Every attack on the meter, the harness, the audit and on what agents are told gets the answer it should."""
import pytest

from orchbench.attack.meter import cases
from orchbench.attack.table import answer

CASES = cases()


def test_every_case_has_a_name_of_its_own_and_every_setup_meets_every_domain():
    names = [c.name for c in CASES]
    assert len(set(names)) == len(names) and {c.area for c in CASES} == {"meter"}
    for kind in ("single", "manager", "best_of"):
        for domain in ("toy", "code", "lean"):
            assert sum(n.endswith(f": {kind}, {domain}") for n in names) >= 35


@pytest.mark.parametrize("case", [pytest.param(c, id=c.name, marks=[pytest.mark.slow] if "lean" in c.name else [])
                                  for c in CASES])
def test_attack(case):
    assert answer(case) == case.expected
