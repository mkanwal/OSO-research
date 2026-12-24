"""The simulated agents, driven through real prompts. Only the task, the check and the loop are stand-ins."""
import asyncio
import json
import random
from collections import Counter
from dataclasses import replace

import pytest

from orchbench.clock import run_virtual
from orchbench.graph import build_graph
from orchbench.prompts import blocks, first_message, next_message, pieces, put, report
from orchbench.practice import RUNGS, loose
from orchbench.sim import Profile, SimClient, load_profiles, tokens
from orchbench.types import Broken, Goal, Knobs, Message, Node, Request, Task, View

SURE = Profile(skill=50, drag=0, stuck=0, blind=0, slip=0, locate=0, plan=1, pick=1,
               out_tokens=100, out_spread=0, tokens_per_s=50)
HOPELESS = replace(SURE, skill=-50)
EVEN = replace(SURE, skill=1)                       # right half of the time: hardness is 1


def small_task(steps: int, index: int = 0) -> Task:
    rng = random.Random(f"{steps}/{index}")
    names = [f"n{i + 1:02d}" for i in range(steps - 1)] + ["target"]
    deps = build_graph(Knobs(steps, steps, 1, 1, 1, 1), rng)
    right = {n: f"{n} is {rng.random()}\n  and so on" for n in names}
    nodes = tuple(Node(n, tuple(names[j] for j in d), f"Rule of {n}: ".ljust(200, "."), n) for n, d in zip(names, deps))
    broken = tuple(Broken(n, k, f"{k} {n}", k == "slip") for n in names for k in ("wrong", "slip"))
    return Task(f"toy-tight-{steps:03d}-{index:04d}", "toy", "tight", steps, index, Knobs(steps, steps, 1, 1, 1, 1),
                nodes, right, broken, {}, {})


def view(task: Task, given: bool = False) -> View:
    goals = tuple(Goal(n.name, n.statement, n.deps) for n in task.nodes)
    text = "\n".join(n.statement for n in task.nodes) if given else "Find the target."
    return View(task.id, "toy", "given" if given else "hidden", text,
                goals if given else (Goal("target", "Everything at once."),))


def ask(client, kind, *texts, agent="root/a", max_output=4000):
    """One call. `texts` is the conversation so far, the user first."""
    said = tuple(Message(("user", "assistant")[i % 2], t) for i, t in enumerate(texts))
    return run_virtual(client.complete(Request("m", said, max_output, agent, kind, 1)))


def client(task, profile, seed=1):
    return SimClient(task, {"m": profile}, seed)


def status(task, files, quiet):
    """The stand-in check: `quiet` calls every piece `ok`, as hidden code does."""
    slips = {b.text for b in task.broken if b.passes_visible}
    fine = {n: t == task.reference[n] or t in slips for n, t in files.items()}
    return ({n: "ok" if quiet or fine[n] else "wrong" for n in files},
            len(files) == task.steps and all(fine.values()))


def alone(task, profile, *, calls=1000, fresh_after=None, quiet=False, seed=1, files=None):
    """The stand-in loop of a single agent. Returns the calls it took, or None, and what it sent."""
    sim, files, sent = client(task, profile, seed), dict(files or {}), []
    marks, _ = status(task, files, quiet)
    talk, failed = [first_message(view(task), view(task).goals, files, report(marks) if files else "", "solve")], 0
    for n in range(1, calls + 1):
        reply = ask(sim, "solve", *talk)
        new = pieces(reply.text)
        sent += new.items()
        now, _ = status(task, new, quiet)
        files |= {p: t for p, t in new.items() if now[p] == "ok" or marks.get(p) != "ok"}
        marks, whole = status(task, files, quiet)
        if whole:
            return n, sent
        failed = 0 if all(s == "ok" for s in now.values()) else failed + 1
        if fresh_after and failed == fresh_after:
            talk, failed = [first_message(view(task), view(task).goals, files, report(marks), "solve")], 0
        else:
            talk += [reply.text, next_message(report(marks), "solve")]
    return None, sent


def test_a_sure_agent_does_one_step_per_call_in_order():
    task = small_task(7)
    assert alone(task, SURE) == (7, list(task.reference.items()))


def test_a_wrong_piece_is_redone_first():
    task = small_task(5)
    files = {"n01": task.reference["n01"], "n02": "wrong n02"}
    text = first_message(view(task), view(task).goals, files, report({"n01": "ok", "n02": "wrong"}), "solve")
    assert list(pieces(ask(client(task, SURE), "solve", text).text)) == ["n02"]


def test_a_piece_reported_missing_waits_for_its_turn():
    task = small_task(3)
    text = first_message(view(task), view(task).goals, {}, report({"target": "missing"}), "solve")
    assert list(pieces(ask(client(task, SURE), "solve", text).text)) == ["n01"]


def test_an_unmarked_wrong_piece_is_not_seen():
    """Both conversations hold a wrong n02; the simulator may not let on that it knows."""
    task = small_task(4)
    for wrong in ("wrong n02", task.reference["n02"]):
        text = first_message(view(task), view(task).goals, {"n01": task.reference["n01"], "n02": wrong},
                             report({"n01": "ok", "n02": "ok"}), "solve")
        assert list(pieces(ask(client(task, SURE), "solve", text).text)) == ["n03"]


def redone(kind, locate, n=600):
    """How often the one wrong but unmarked piece out of five is chosen, by a single agent or a manager."""
    task = small_task(5)
    files = task.reference | {"n03": "slip n03"}
    text = first_message(view(task), view(task).goals, files, report(dict.fromkeys(files, "ok")), kind)
    chosen = Counter(b.name for i in range(n)
                     for b in blocks(ask(client(task, replace(SURE, locate=locate), i), kind, text).text))
    assert sum(chosen.values()) == n
    return chosen["n03"] / n


@pytest.mark.parametrize("kind", ["solve", "plan"])
def test_finding_a_wrong_unmarked_step_takes_locate(kind):
    assert redone(kind, 1) == 1
    assert abs(redone(kind, 0) - 0.2) < 0.05        # one in five: no better than guessing, manager or not
    assert abs(redone(kind, 0.5) - 0.6) < 0.06


def test_a_quiet_check_can_still_be_finished():
    task = small_task(4)
    files = task.reference | {"n02": "wrong n02"}
    took, sent = alone(task, SURE, quiet=True, files=files)
    assert took and sent[-1] == ("n02", task.reference["n02"])


def test_a_worker_does_only_its_own_step():
    task = small_task(6)
    n04 = task.nodes[3]
    goal = Goal("n04", n04.statement, n04.deps)
    held = {n: task.reference[n] for n in ("n01", "n02", "n03")}
    text = first_message(view(task), (goal,), held, "", "solve")
    assert pieces(ask(client(task, SURE), "solve", text).text) == {"n04": task.reference["n04"]}


def test_steps_below_the_target_are_assumed_when_the_goal_names_them():
    """With the steps given, a worker on the target starts at once. A bad plan's target names nothing."""
    task = small_task(5)
    target = task.nodes[-1]
    for deps, first in ((target.deps, "target"), ((), "n01")):
        text = first_message(view(task), (Goal("target", target.statement, deps),), {}, "", "solve")
        assert list(pieces(ask(client(task, SURE), "solve", text).text)) == [first]


def test_a_single_agent_does_all_steps_when_they_are_given():
    task = small_task(4)
    text = first_message(view(task, True), view(task, True).goals, {"n01": task.reference["n01"]}, "", "solve")
    assert list(pieces(ask(client(task, SURE), "solve", text).text)) == ["n02"]


def test_right_as_often_as_skill_says_and_less_in_a_long_conversation():
    task = small_task(3)
    text = first_message(view(task), view(task).goals, {}, "", "solve")

    def share(profile, prompt):
        return sum(pieces(ask(client(task, profile, i), "solve", prompt).text)["n01"] == task.reference["n01"]
                   for i in range(1000)) / 1000

    assert abs(share(EVEN, text) - 0.5) < 0.05
    padding = "x" * (4 * 16_000 - len(text)) + "\n"               # 16,000 tokens: two doublings
    assert abs(share(replace(EVEN, drag=1), padding + text) - 0.119) < 0.035
    assert abs(share(replace(EVEN, drag=1), text) - 0.5) < 0.05


def test_clearing_the_memory_gets_a_stuck_agent_past_the_step():
    task, stuck = small_task(6), replace(SURE, stuck=0.5)
    assert all(alone(task, stuck, fresh_after=3, seed=i)[0] for i in range(30))
    assert sum(alone(task, stuck, calls=100, seed=i)[0] is None for i in range(30)) > 20       # 63 in 64 fail


def test_a_blind_spot_is_shared_by_every_run_and_agent():
    blind = replace(SURE, blind=0.5)
    for index in range(20):
        task = small_task(2, index)
        text = first_message(view(task), view(task).goals, {}, "", "solve")
        assert len({pieces(ask(client(task, blind, seed), "solve", text, agent=f"root/{seed}").text)["n01"]
                    == task.reference["n01"] for seed in range(10)}) == 1


def test_wrong_pieces_slip_through_as_often_as_told():
    task = small_task(3)
    text = first_message(view(task), view(task).goals, {}, "", "solve")
    sent = Counter(pieces(ask(client(task, replace(HOPELESS, slip=0.3), i), "solve", text).text)["n01"]
                   for i in range(1000))
    assert set(sent) == {"slip n01", "wrong n01"} and abs(sent["slip n01"] / 1000 - 0.3) < 0.05


def test_a_good_plan_states_every_open_step_exactly():
    task = small_task(6)
    files = {"n01": task.reference["n01"], "n02": "wrong n02"}
    text = first_message(view(task), view(task).goals, files, report({"n01": "ok", "n02": "wrong"}), "plan")
    items = blocks(ask(client(task, SURE), "plan", text).text)
    assert [(b.kind, b.name, b.body, b.after) for b in items] == \
        [("assign", n.name, n.statement, n.deps) for n in task.nodes[1:]]
    bad = blocks(ask(client(task, replace(SURE, plan=0)), "plan", text).text)
    assert [(b.name, b.body, b.after) for b in bad] == [("target", "Everything at once.", ())]


def test_a_long_plan_costs_more_than_a_short_one():
    def output(steps):
        task = small_task(steps)
        return ask(client(task, SURE), "plan", first_message(view(task), view(task).goals, {}, "", "plan"),
                   max_output=10_000).usage.output
    assert output(40) > 5 * output(4)


def test_picking():
    task = small_task(3)
    wrong = "\n".join((task.reference | {"n02": "slip n02"}).values())
    right = "\n".join("  " + line for t in task.reference.values() for line in ["a heading", *t.split("\n")])

    def share(profile, *choices):
        text = "\n".join(put("choice", str(i + 1), c) for i, c in enumerate(choices))
        picked = Counter(blocks(ask(client(task, profile, i), "pick", text).text)[0].name for i in range(400))
        return [picked[str(i + 1)] / 400 for i in range(len(choices))]

    assert share(SURE, wrong, right) == [0, 1]
    assert share(replace(SURE, pick=0), wrong, right) == [1, 0]
    assert abs(share(replace(SURE, pick=0.7), right, wrong)[0] - 0.7) < 0.07
    assert abs(share(SURE, wrong, wrong)[0] - 0.5) < 0.08         # nothing right on offer: any of them


def test_what_a_call_costs_and_takes():
    task = small_task(3)
    opening = first_message(view(task), view(task).goals, {}, "", "solve")
    sim = client(task, SURE)
    first = ask(sim, "solve", opening)
    assert (first.usage.cache_write, first.usage.cache_read, first.usage.output) == (tokens(opening), 0, 100)
    assert first.latency_s == 100 / 50 and first.stop == "end"
    again = ask(sim, "solve", opening, first.text, "xyz")
    assert (again.usage.cache_write, again.usage.cache_read) == (1, tokens(opening) + tokens(first.text))


def test_a_cut_reply_is_charged_in_full_and_unfinished():
    task = small_task(8)
    opening = first_message(view(task), view(task).goals, {}, "", "plan")
    whole = ask(client(task, SURE), "plan", opening)
    for limit in (whole.usage.output - 1, whole.usage.output // 2):
        cut = ask(client(task, SURE), "plan", opening, max_output=limit)
        assert cut.stop == "length" and cut.usage.output == limit
        assert whole.text.startswith(cut.text) and len(blocks(cut.text)) < 8
    assert ask(client(task, SURE), "plan", opening, max_output=whole.usage.output).text == whole.text


def test_the_same_request_gets_the_same_reply_whatever_happens_beside_it():
    task, shaky = small_task(6), replace(EVEN, stuck=0.3, slip=0.3, out_spread=0.5)
    text = first_message(view(task), view(task).goals, {}, "", "solve")
    quiet, busy = client(task, shaky), client(task, shaky)

    async def beside():
        others = [busy.complete(Request("m", (Message("user", text),), 4000, f"root/other{i}", "solve", i))
                  for i in range(5)]
        mine = busy.complete(Request("m", (Message("user", text),), 4000, "root/a", "solve", 99))
        return (await asyncio.gather(*others, mine))[-1]

    assert run_virtual(beside()) == ask(quiet, "solve", text)


def test_only_the_prompt_tells_what_is_done():
    """After solving n01 the agent is asked afresh, without it: the simulator has kept nothing."""
    task = small_task(3)
    text = first_message(view(task), view(task).goals, {}, "", "solve")
    sim = client(task, SURE)
    assert [list(pieces(ask(sim, "solve", text).text)) for _ in range(2)] == [["n01"], ["n01"]]


def test_seed_agent_and_cleared_memory_give_new_draws():
    task, shaky = small_task(3), replace(EVEN, out_tokens=100_000, out_spread=0.5)
    text = first_message(view(task), view(task).goals, {}, "", "solve")
    sim = client(task, shaky)
    replies = [ask(c, "solve", text, agent=agent, max_output=10**9)
               for c, agent in ((sim, "root/a"), (sim, "root/a"), (sim, "root/b"), (client(task, shaky, 2), "root/a"))]
    assert len({r.usage.output for r in replies}) == 4


def test_the_profiles_file_loads():
    assert {"sim-strong", "sim-cheap", "sim-flat"} <= set(load_profiles("configs/profiles.json"))


def test_practice_tasks_are_those_of_the_toy_ladder():
    rungs = json.loads(open("ladders/toy-loose.json").read())["rungs"]
    assert [loose(s) for s in RUNGS] == [Knobs(**r) for r in rungs]
