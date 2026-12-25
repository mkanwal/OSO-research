"""The export for the race page: what one run did and when, from its log."""
import re
from fractions import Fraction

from orchbench.money import dollars

RIGHT, LOOKS_RIGHT, WRONG = 1, 2, 3                       # the state of a step
ENDINGS = {("failed", "done"): 1, ("failed", "money"): 2}     # outcome codes; 0 finished, 3 anything else
ROLES = {"solver": "solver", "boss": "manager", "worker": "worker", "picker": "picker"}     # by an agent's own name


def nodes_of(task) -> list[tuple[str, list[str]]]:
    """(name, names it builds on) of every step, from a Task or from the dict in its file."""
    if isinstance(task, dict):
        return [(n["name"], list(n["deps"])) for n in task["nodes"]]
    return [(n.name, list(n.deps)) for n in task.nodes]


def try_of(name: str, setup_args: dict) -> int | None:
    """The try, from 0, that an agent or context of best_of belongs to."""
    found = setup_args["kind"] == "best_of" and re.match(r"root/try(\d+)(/|$)", name)
    return int(found[1]) - 1 if found else None


def agents_of(log: list[dict], setup_args: dict) -> list[dict]:
    """Every agent and context the log names, in the order of their first appearance."""
    named = {"call": "agent", "refused": "agent", "check": "by", "note": "by", "propose": "ctx"}
    names = dict.fromkeys(e[named[e["e"]]] for e in log if named.get(e["e"]) in e)
    roles = {e["agent"]: e["role"] for e in log if e["e"] == "call"}
    return [{"id": n, "role": roles.get(n) or ROLES.get(n.split("/")[-1], "ctx"), "try": try_of(n, setup_args)}
            for n in names]


def targets_of(log: list[dict], steps: dict[str, int]) -> dict[int, list[int]]:
    """Call number -> the steps it was working towards. A worker's name says it; otherwise they are the steps whose
    pieces differ in the next check or proposal of the same context."""
    targets, waiting, held = {}, {}, {}
    for e in log:
        if e["e"] == "call":
            targets[e["call"]] = []
            named = re.search(r"/r\d+-([^/]+)", e["agent"])
            if e["kind"] != "solve":
                continue
            if named and named[1] in steps:
                targets[e["call"]] = [steps[named[1]]]
            else:
                waiting.setdefault(e["agent"].rsplit("/", 1)[0], []).append(e["call"])
        elif e["e"] == "propose" or e["e"] == "check" and e["level"] == "visible":
            context = e["ctx"] if e["e"] == "propose" else e["by"].rsplit("/", 1)[0]
            pieces = {n: v if e["e"] == "propose" else v[0] for n, v in e["pieces"].items()}
            before = held.setdefault(context, {})
            changed = sorted(steps[n] for n, sha in pieces.items() if n in steps and before.get(n) != sha)
            before.update(pieces)
            for call in waiting.pop(context, []):
                targets[call] = changed
    return targets


def handed_of(log: list[dict], setup_args: dict) -> list[int]:
    """The tries whose answer is the one best_of handed in."""
    last = {e["ctx"]: e["pieces"] for e in log if e["e"] == "propose"}
    if setup_args["kind"] != "best_of" or not last.get("root"):
        return []
    return [i for i in range(setup_args["k"]) if last.get(f"root/try{i + 1}") == last["root"]]


def fuses_of(budget: str, setup_args: dict) -> list[float]:
    """The money each fuse starts with, in dollars: the run's cap, or each try's share of it."""
    cap = dollars(budget)
    if setup_args["kind"] != "best_of":
        return [cap / 1e12]
    k = setup_args["k"]
    return [int(cap * (1 - Fraction(setup_args["pick_reserve"])) // k) / 1e12] * k


def timeline(events: list[dict], nodes: list[tuple[str, list[str]]], setup_args: dict) -> dict:
    """A run's log, with the steps of its task and the arguments of its setup -> what the page replays."""
    start, end = events[0], events[-1]
    steps = {name: i for i, (name, _) in enumerate(nodes)}
    agents = agents_of(events, setup_args)
    agent = {a["id"]: i for i, a in enumerate(agents)}
    targets = targets_of(events, steps)
    handed = handed_of(events, setup_args)
    states, unplaced, passed, ev = {}, set(), set(), []
    for e in events:
        if e["e"] == "call":
            ev.append(["c", e["t0"], e["t1"], agent[e["agent"]], e["cost"] / 1e12, targets[e["call"]]])
        elif e["e"] == "refused":
            left = e["left"] / 1e12 if "left" in e else None          # a prompt too long to read says no money
            ev.append(["r", e["t"], agent[e["agent"]], left])
        elif e["e"] == "propose":
            unplaced |= e["pieces"].keys() - steps.keys()
        elif e["e"] == "check":
            unplaced |= e["pieces"].keys() - steps.keys()
            by, final, own = e["by"], e["level"] == "final", try_of(e["by"], setup_args)
            found = {steps[n]: WRONG if status != "ok" else RIGHT if n in e["matched"] else LOOKS_RIGHT
                     for n, (_, status) in e["pieces"].items() if n in steps}
            scopes = [own or 0]
            if by == "root" and setup_args["kind"] == "best_of":      # of the answer handed in
                scopes = handed or [0]
                found = found if handed else {}
            elif final and by != "root" and by != f"root/try{(own or 0) + 1}":
                found = {}                                            # a worker's answer, never handed in
            for scope in scopes:
                state = states.setdefault(scope, {})
                changed = [[node, s] for node, s in sorted(found.items()) if state.get(node) != s]
                state.update(found)
                ev.append(["k", e["t"], agent[by], scope, final, e["ok"], changed])
                if final and e["ok"] and (own is not None or scope in handed):
                    passed.add(scope)
    return {
        "run": start["spec"]["run_id"], "cap": dollars(start["spec"]["budget_usd"]) / 1e12,
        "spent": end["spent"] / 1e12, "wall": end["wall_s"],
        "outcome": 0 if end["status"] == "finished" else ENDINGS.get((end["status"], end["stop"]), 3),
        "status": end["status"], "stop": end["stop"], "standing": end["steps_standing"],
        "unplaced": len(unplaced), "agents": agents, "fuses": fuses_of(start["spec"]["budget_usd"], setup_args),
        "handed": handed, "checker": min(passed, default=None),
        "ev": sorted(ev, key=lambda x: x[1]),
    }
