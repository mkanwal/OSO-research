"""The export for the race page: one run's timeline, on toy runs."""
from dataclasses import asdict
from fractions import Fraction

import pytest
from toy_run import BEST, MANAGER, SINGLE, Client, right, run, task, wrong

from orchbench import viewer
from orchbench.money import dollars


def made(setup, t, folder, client=None, budget="0.50", **changes):
    """-> (result, log, timeline)"""
    result, log = run(setup, t, client, budget=budget, folder=folder, **changes)
    return result, log, viewer.timeline(log, viewer.nodes_of(t), setup)


def checks(tl):
    return [e for e in tl["ev"] if e[0] == "k"]


def calls(tl):
    return [e for e in tl["ev"] if e[0] == "c"]


def right_at_end(tl, scope):
    state = {}
    for e in checks(tl):
        if e[3] == scope:
            state.update(dict(e[6]))
    return sum(s == 1 for s in state.values())


@pytest.mark.parametrize("setup", [SINGLE, MANAGER, BEST], ids=["single", "manager", "best_of"])
def test_money_steps_and_outcome_match_the_log(tmp_path, setup):
    t = task(6)
    result, log, tl = made(setup, t, tmp_path)
    assert abs(sum(e[4] for e in calls(tl)) - result.spent / 1e12) < 1e-9
    assert abs(tl["spent"] - result.spent / 1e12) < 1e-9 and tl["wall"] == result.wall_s
    assert tl["outcome"] == {("finished", "done"): 0, ("failed", "done"): 1,
                             ("failed", "money"): 2}.get((result.status, result.stop), 3)
    assert tl["standing"] == result.steps_standing
    assert (tl["run"], tl["cap"], tl["status"], tl["stop"]) == ("run", 0.5, result.status, result.stop)
    if setup is not BEST or tl["handed"]:                       # replaying the "k" events gives the same count
        assert right_at_end(tl, scope=(tl["handed"] or [0])[0]) == result.steps_standing


@pytest.mark.parametrize("setup", [SINGLE, MANAGER, BEST], ids=["single", "manager", "best_of"])
def test_events_are_sorted_and_only_changes_are_kept(tmp_path, setup):
    _, _, tl = made(setup, task(9), tmp_path)
    times = [e[1] for e in tl["ev"]]
    assert times == sorted(times)
    now = {}
    for e in checks(tl):
        for node, state in e[6]:
            assert now.get((e[3], node)) != state
            now[e[3], node] = state
    assert now


def test_a_step_that_passes_visible_checks_but_is_wrong_is_state_2(tmp_path):
    t = task(4)
    replies = [wrong(t, "n01", "looks-right"), right(t, "n01", "n02", "n03", "target")]
    _, _, tl = made(SINGLE, t, tmp_path, Client(lambda r, n: replies[n]))
    assert [e[6] for e in checks(tl)][0] == [[0, 2]]
    assert [0, 1] in checks(tl)[1][6] and checks(tl)[-1][4:6] == [True, True]
    assert [e[5] for e in calls(tl)] == [[0], [0, 1, 2, 3]]     # the steps whose pieces each call changed
    assert tl["agents"][calls(tl)[0][3]] == {"id": "root/solver", "role": "solver", "try": None}


def test_worker_calls_point_at_the_step_in_their_name(tmp_path):
    t = task(6)
    _, _, tl = made(MANAGER, t, tmp_path)
    names = [n.name for n in t.nodes]
    targets = {tl["agents"][e[3]]["id"]: e[5] for e in calls(tl)}
    assert targets["root/r1-n02/worker"] == [names.index("n02")]
    assert targets["root/boss"] == []
    assert {a["role"] for a in tl["agents"]} == {"manager", "worker", "ctx"}
    assert (tl["handed"], tl["checker"], tl["fuses"]) == ([], None, [tl["cap"]])


def test_tries_have_their_own_fuse_and_scope(tmp_path):
    t = task(6)
    _, _, tl = made(BEST, t, tmp_path)
    cap = int(dollars("0.50") * (1 - Fraction("0.05")) // 3) / 1e12
    assert tl["fuses"] == [cap] * 3
    assert {e[3] for e in checks(tl)} == {0, 1, 2}
    assert {a["try"] for a in tl["agents"] if a["id"].startswith("root/try")} == {0, 1, 2}
    assert next(a for a in tl["agents"] if a["id"] == "root")["try"] is None


def test_the_handed_in_try_and_the_checkers_try(tmp_path):
    t = task(4)
    good = right(t, *t.reference)
    bad = right(t, "n01", "n02", "n03") + "\n" + wrong(t, "target", "looks-right")

    def say(r, n):
        if r.kind == "pick":
            return ""                                           # the first candidate stands: the wrong one
        return [bad, good, bad][int(r.agent.split("/")[1][3:]) - 1] if n == 0 else ""

    _, _, tl = made(BEST, t, tmp_path, Client(say), budget="2.00")
    assert (tl["handed"], tl["checker"], tl["outcome"]) == ([0, 2], 1, 1)
    last = [e for e in checks(tl) if e[4] and tl["agents"][e[2]]["id"] == "root"]
    assert [e[3] for e in last] == [0, 2]                       # the check of the answer, once for each try


def test_a_run_refused_at_once_is_still_a_timeline(tmp_path):
    _, _, tl = made(SINGLE, task(4), tmp_path, budget="0.0001")
    assert not calls(tl) and tl["outcome"] == 2 and tl["spent"] == 0
    refused = next(e for e in tl["ev"] if e[0] == "r")
    assert tl["agents"][refused[2]]["role"] == "solver" and refused[3] == 0.0001


def test_other_endings_are_outcome_3(tmp_path):
    result, _, tl = made(SINGLE, task(9), tmp_path, wall_limit_s=0.5)
    assert tl["outcome"] == 3 and (tl["status"], tl["stop"]) == (result.status, result.stop) == ("failed", "time")


def test_a_piece_with_no_step_of_its_name_is_unplaced():
    log = [
        {"e": "start", "t": 0, "spec": {"run_id": "hand", "budget_usd": "0.50"}},
        {"e": "check", "t": 1, "by": "root/solver", "level": "visible", "ok": False,
         "pieces": {"zz": ["s1", "ok"], "target": ["s2", "wrong"]}, "matched": {}},
        {"e": "check", "t": 2, "by": "root/solver", "level": "visible", "ok": False,
         "pieces": {"zz": ["s1", "ok"]}, "matched": {}},
        {"e": "end", "t": 2, "status": "failed", "stop": "gave_up", "spent": 0, "wall_s": 2, "steps_standing": 0},
    ]
    tl = viewer.timeline(log, [("target", [])], SINGLE)
    assert tl["unplaced"] == 1 and [e[6] for e in checks(tl)] == [[[0, 3]], []]


def test_a_final_check_of_a_workers_own_answer_changes_no_step():
    """It is of an answer that was never handed in, and comes after the check of the one that was."""
    log = [
        {"e": "start", "t": 0, "spec": {"run_id": "hand", "budget_usd": "0.50"}},
        {"e": "check", "t": 1, "by": "root", "level": "final", "ok": True,
         "pieces": {"target": ["s1", "ok"]}, "matched": {"target": "target"}},
        {"e": "check", "t": 1, "by": "root/r1-target", "level": "final", "ok": False,
         "pieces": {"target": ["s2", "wrong"]}, "matched": {}},
        {"e": "end", "t": 1, "status": "finished", "stop": "done", "spent": 0, "wall_s": 1, "steps_standing": 1},
    ]
    tl = viewer.timeline(log, [("target", [])], MANAGER)
    assert [e[6] for e in checks(tl)] == [[[0, 1]], []] and right_at_end(tl, 0) == 1


def test_nodes_of_a_task_and_of_its_file_agree():
    t = task(4)
    assert viewer.nodes_of(t) == viewer.nodes_of(asdict(t))
    assert viewer.nodes_of(t)[-1] == ("target", ["n01", "n02", "n03"])
