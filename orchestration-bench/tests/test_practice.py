"""The practice run's own parts, and the simulated agents inside the real harness."""
import json
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from orchbench import practice, run, store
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
    monkeypatch.setattr(store, "TASKS", tmp_path / "tasks")


HERE = SimpleNamespace(map=lambda work, jobs, chunksize=1: list(map(work, jobs)))      # a pool of this process


def some_runs(rate, n=4000, spend=0.2, seed=0):
    """Rows as `play` gives them."""
    rng = np.random.default_rng(seed)
    rows = np.zeros((n, len(practice.COLUMNS)))
    rows[:, 0] = rows[:, 1] = rng.random(n) < rate
    rows[:, 2], rows[:, 3] = np.round(rng.uniform(0.5, 1.5, n) * spend * 1e12), rng.uniform(50, 150, n)
    return rows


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


def test_what_a_check_should_say_of_each_piece():
    def said(goal=WHOLE, final=False, piece="target", **change):
        return practice.should_say(task, goal, {**task.reference, **change}, piece, final)
    task = get_domain("toy").make(loose(4), "loose", 1, 0)
    below = task.nodes[-1].deps[0]
    slip = next(b.text for b in task.broken if b.node == below and b.passes_visible)
    assert said() is True and said(target="junk") is False
    assert said(piece=below, **{below: slip}) is True and said(piece=below, final=True, **{below: slip}) is False
    assert said(**{below: slip}) is None                       # right, but rests on a wrong one
    assert said(goal="target", **{below: slip}) is True        # checked alone: the rest is taken for granted
    task = replace(task, domain="code")                        # never says which piece of the whole is wrong
    assert said(target="junk") is None and said(goal="target", target="junk") is False and said() is True


def edit_checks(folder, change):
    """Rewrites the first visible check of the logs that `change` agrees to change."""
    for log in sorted((folder / "logs").iterdir()):
        events = [json.loads(line) for line in log.read_text().splitlines()]
        if any(e["e"] == "check" and e["level"] == "visible" and change(e) for e in events):
            old = log.read_text()
            log.write_text("\n".join(map(json.dumps, events)) + "\n")
            return lambda: log.write_text(old)
    raise AssertionError("no such check")


def test_a_wrong_verdict_or_status_in_the_logs_is_found():
    folder = run.run_experiment(practice.shorter("toy", False, 9, QUICK), 1)
    verdicts, statuses, wrong = practice.compare_with_sent(folder)
    assert verdicts > 100 and statuses > 100 and not wrong

    def other_verdict(e):
        e["ok"], found = False, e["ok"]
        return found

    def blame_moved(e):                                        # `ok` for the wrong pieces, `wrong` for the right ones
        pieces = e["pieces"].values()
        found = {s for _, s in pieces} == {"ok", "wrong"}
        for piece in pieces if found else ():
            piece[1] = "ok" if piece[1] == "wrong" else "wrong"
        return found

    undo = edit_checks(folder, other_verdict)
    assert len(practice.compare_with_sent(folder)[2]) == 1
    undo()
    edit_checks(folder, blame_moved)
    assert len(practice.compare_with_sent(folder)[2]) >= 2


def test_cost_is_not_judged_where_too_few_runs_finish():
    size = replace(QUICK, trials=20)
    few = some_runs(0)
    few[:3, :2] = 1                                            # 3 of 4,000 finish, as in the plain world at 13 steps
    world = {"cost_steps": [6, 13], "cost_runs": 40, "budget_usd": "0.40"}
    table = {("x", 6): some_runs(0.8), ("x", 13): few, ("x", 19): few}
    costs = practice.judge_costs(HERE, "w", world, table, 1, size)
    assert [(c["steps"], c["judged"]) for c in costs] == [(6, True), (6, True), (13, False)]
    assert all(c["trials"] == 20 and c["held"] >= 15 for c in costs[:2])
    c = {"worlds": {}, "coverage": [], "winners": [], "costs": costs}
    text = "\n".join(practice.show_c(c))
    assert "| w | x | 13 | 0.00075 |" in text and "| 20 |" in text


@pytest.mark.parametrize("rate, spend, met", [(0.6, 0.2, True), (0.5, 0.2, False), (0.6, 0.21, False)])
def test_two_copies_that_differ_are_noticed(monkeypatch, rate, spend, met):
    monkeypatch.setattr(practice, "DESIGNS", {"5 per rung": (5, 0)})
    size = replace(QUICK, trials=5)
    first = {("single", s): some_runs(0.6, seed=s) for s in RUNGS}
    monkeypatch.setattr(practice, "play_world", lambda pool, world, size, todo: {
        (name, s): some_runs(*((rate, 4000, spend) if s == 9 else (0.6,)), seed=100 + s) for name, s in todo})
    d = practice.study_d(HERE, size, {"plain": (first, WORLDS["base"])})
    assert next(m for m in d["marks"] if "copies agree" in m["mark"])["met"] == met
    row = next(line for line in practice.show_d(d) if line.startswith("| 9 |"))
    assert row.endswith("| yes |" if met else "| NO |")


def test_saved_runs_are_not_used_again_after_a_price_change(tmp_path):
    prices = json.loads(Path("prices/sim-2026-12-24.json").read_text())
    sheet = tmp_path / "prices.json"
    sheet.write_text(json.dumps(prices))
    cell = practice.Cell("single", SETUPS["single"], 3, "toy", "5.00", WORLDS["base"]["settings"],
                         WORLDS["base"]["profile"], str(sheet), 2, 1)
    before = practice.play(cell)
    prices["models"]["sim-strong"]["output"] = "200"
    sheet.write_text(json.dumps(prices))
    assert practice.play(cell)[:, 2].sum() > 3 * before[:, 2].sum()


def test_the_summary_says_what_was_changed_and_how_the_quick_form_judges(tmp_path):
    world = {"note": "Changed after a first look: x.", "crossings": {}, "rates": {}, "fall_per_rung": {},
             "expected": []}
    c = {"worlds": {"w": world}, "coverage": [], "winners": [], "costs": [], "marks": []}
    practice.write_summary(tmp_path, {"C": c}, True)
    text = (tmp_path / "summary.md").read_text()
    assert "Changed after a first look: x." in text
    assert "within its mark plus 0.3 rung" in text and "on the exact curves only" in text
