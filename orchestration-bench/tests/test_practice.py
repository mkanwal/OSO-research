"""The practice run's own parts, and the simulated agents inside the real harness."""
import json
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pytest

from orchbench import practice, run
from orchbench.config import seed_for
from orchbench.money import PriceSheet
from orchbench.practice import QUICK, RUNGS, Curve, loose, needed, never_rising, observe, should_pass
from orchbench.sim import SimClient, load_profiles
from orchbench.store import get_domain
from orchbench.types import WHOLE, RunSpec, Settings

PRICES = PriceSheet("prices/sim-2026-12-24.json")
WORLDS = json.loads(Path("configs/practice-worlds.json").read_text())
SETUPS = WORLDS["base"]["setups"]
STRONG = load_profiles("configs/profiles.json")["sim-strong"]


@pytest.fixture(autouse=True)
def build_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setattr(practice, "BUILD", tmp_path / "build")
    monkeypatch.setattr(run, "RUNS", tmp_path / "runs")


def toy_run(setup, profile, *, steps=6, budget="0.40", index=0, domain="toy", label="x"):
    d = get_domain(domain)
    task = d.make(loose(steps), "loose", index, index)
    run_id = f"{label}__{budget}__{task.id}"
    spec = RunSpec(run_id, label, SETUPS[setup], task.id, budget, Settings(**WORLDS["base"]["settings"]),
                   seed_for(1, run_id))
    return run.run_one(spec, task, d, SimClient(task, {"sim-strong": profile}, spec.seed), PRICES, None, True)


def test_every_exact_case_passes_at_three_rungs():
    with Pool(2) as pool:
        out = practice.study_b(pool, QUICK)
    assert len(out["cases"]) >= 3 * 6 and all(row[4] for row in out["cases"])


@pytest.mark.parametrize("setup", list(SETUPS))
def test_a_run_that_ends_at_its_cap_is_never_void(setup):
    ends = [toy_run(setup, STRONG, steps=40, budget=b, index=i) for b in ("0.02", "0.11", "0.30") for i in range(10)]
    assert {r.status for r in ends} == {"failed"} and "money" in {r.stop for r in ends}
    assert not {r.stop for r in ends} & {"setup_error"}


def test_two_copies_of_one_setup_have_different_outcomes():
    a, b = ([toy_run("single", STRONG, label=label, index=i) for i in range(10)] for label in ("one", "two"))
    assert [r.spent for r in a] != [r.spent for r in b]
    assert [r.spent for r in a] == [toy_run("single", STRONG, label="one", index=i).spent for i in range(10)]


@pytest.mark.parametrize("setup", ["single", "manager"])
def test_a_wrong_piece_nobody_marks_can_still_be_put_right(setup):
    shaky = replace(STRONG, skill=2, slip=0, stuck=0, blind=0, locate=0.5, plan=1)   # half the pieces are wrong
    ends = [toy_run(setup, shaky, budget="20", index=i, domain="toy-quiet") for i in range(10)]
    assert {r.status for r in ends} == {"finished"}


def test_the_pick_reads_the_answers_as_the_harness_shows_them():
    """With `pick` 1 a right answer on offer is always chosen, with 0 never while a wrong one is there too."""
    slippery = replace(STRONG, slip=0.5, stuck=0, blind=0)
    for sure, own in ((1, 1), (0, 0)):
        ends = [toy_run("best_of_3", replace(slippery, pick=sure), steps=4, budget="20", index=i) for i in range(40)]
        won, possible = sum(r.status == "finished" for r in ends), sum(r.ceiling for r in ends)
        assert possible > 30 and (won == possible if own else won < possible / 2)


def test_curves():
    assert never_rising([0.9, 0.95, 0.5, 0.6, 0.1]) == pytest.approx((0.925, 0.925, 0.55, 0.55, 0.1))
    c = Curve((3, 4, 5, 6), (0.9, 0.7, 0.3, 0.1))
    assert c.crossing(0.5) == (pytest.approx(4.5), "on") and c.crossing(0.8) == (pytest.approx(3.5), "on")
    assert c.crossing(0.95) == (3, "below") and c.crossing(0.05) == (6, "above")


def test_binomial_tails():
    assert practice.at_least(2, 3, 0.5) == pytest.approx(0.5) and practice.at_least(0, 3, 0.2) == pytest.approx(1)
    assert practice.at_least(1000, 2000, 0.5) == pytest.approx(0.5, abs=0.01)
    assert [practice.at_least(k, 5, p) for k, p in ((5, 1.0), (1, 0.0), (0, 0.0))] == [1, 0, 1]


def test_the_slope_of_a_curve():
    curve = practice.falling(2)
    steps = tuple(range(3, 41))
    assert practice.fall(Curve(steps, tuple(map(curve, steps)))) == pytest.approx(2, abs=0.05)
    assert practice.fall(Curve(steps, (0.6,) * len(steps))) is None


def test_a_small_experiment_puts_extra_runs_where_the_setup_starts_to_fail():
    rates = np.array([practice.falling(4)(s) for s in RUNGS])
    fit = observe(rates, 5, 40, np.random.default_rng(1))
    assert abs(practice.rungs_between(fit.crossing(0.5).steps, 11)) < 0.5


def test_runs_needed_are_read_between_the_sizes_tried():
    assert needed((5, 10, 20), [0.1, 0.4, 0.8]) == "about 20"
    assert needed((5, 10, 20), [0.9, 1, 1]) == "5 or fewer"
    assert needed((5, 10, 20), [0.1, 0.2, 0.3]) == "over 20"


def test_what_a_check_should_say():
    task = get_domain("toy").make(loose(4), "loose", 1, 0)
    right, slip = task.reference, {b.node: b.text for b in task.broken if b.passes_visible}
    assert should_pass(task, WHOLE, right, True) is True
    assert should_pass(task, WHOLE, right | {"n02": slip["n02"]}, True) is False
    assert should_pass(task, WHOLE, right | {"n02": slip["n02"]}, False) is True
    assert should_pass(task, WHOLE, right | {"n01": slip["n01"], "n02": slip["n02"]}, False) is None
    assert should_pass(task, WHOLE, right | {"n01": slip["n01"], "n02": "junk"}, False) is False
    assert should_pass(task, WHOLE, {"n01": right["n01"]}, False) is False
    assert should_pass(task, "n01", {"n01": right["n01"]}, False) is True


def test_a_wrong_verdict_in_the_logs_is_found():
    folder = run.run_experiment(practice.shorter("toy", False, 9, QUICK), 1)
    checked, wrong = practice.compare_with_sent(folder)
    assert checked > 100 and not wrong
    log = next(p for p in (folder / "logs").iterdir() if '"ok": true, "why": "ok"' in p.read_text())
    log.write_text(log.read_text().replace('"ok": true, "why": "ok"', '"ok": false, "why": "ok"', 1))
    assert len(practice.compare_with_sent(folder)[1]) == 1
