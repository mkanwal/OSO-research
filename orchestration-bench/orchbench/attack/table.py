"""The table of attacks on our own checkers: what each should answer, and what it did answer."""
import importlib
from collections.abc import Callable
from dataclasses import dataclass

AREAS = ("code", "lean", "meter")        # orchbench/attack/<area>.py, each with cases() -> list[Case]


@dataclass(frozen=True)
class Case:
    area: str
    name: str
    expected: str                        # what the checker should answer
    run: Callable[[], str]               # attacks the checker and returns what it answered


def answer(case: Case) -> str:
    """What the checker answered. An exception inside it is its answer, not a crash of ours."""
    try:
        return str(case.run())
    except KeyboardInterrupt:
        raise
    except BaseException as e:
        return " ".join(f"{type(e).__name__}: {e}".split())[:200]


def main(area: str | None = None) -> int:
    """Runs the cases of one area, or of all, and prints them. 1 if any answer is not the expected one."""
    count = wrong = 0
    for name in [area] if area else AREAS:
        for case in importlib.import_module(f"orchbench.attack.{name}").cases():
            got = answer(case)
            bad = got != case.expected
            count, wrong = count + 1, wrong + bad
            print(f"{'MISMATCH' if bad else 'as expected':<12} {case.area:<6} {case.name:<60} "
                  f"expected: {case.expected:<14} got: {got}", flush=True)
    print(f"{count} cases, {wrong} not as expected")
    return 1 if wrong or not count else 0
