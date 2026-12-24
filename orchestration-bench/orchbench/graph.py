"""The dependency graph of a task, built from the knobs. Used by every domain."""
import random

from orchbench.types import Knobs


def build_graph(k: Knobs, rng: random.Random) -> tuple[tuple[int, ...], ...]:
    """deps[i] lists the nodes i depends on, all smaller than i. The last node is the target.
    The longest chain has exactly k.depth nodes and every node is needed by the target. With coupling 0
    the graph is a tree: every node is used by exactly one other."""
    rest, layers = k.nodes - 1, k.depth - 1
    if min(k.nodes, k.depth, k.width, k.fan_in) < 1 or k.coupling < 0 or rest < layers or (rest and not layers):
        raise ValueError(f"no graph with {k}")
    sizes = [1] * layers + [1]                        # first layer first; never growing towards the target
    for _ in range(rest - layers):
        room = [i for i, s in enumerate(sizes[:-1]) if s < min(k.width, k.fan_in * sizes[i + 1])
                and (i == 0 or s < sizes[i - 1])]
        if not room:
            raise ValueError(f"no graph with {k}")
        sizes[rng.choice(room)] += 1
    layer, start = [], 0
    for s in sizes:
        layer.append(range(start, start + s)); start += s
    deps: list[set[int]] = [set() for _ in range(k.nodes)]
    for a, b in zip(layer, layer[1:]):                # deal each layer out evenly to the next
        users = rng.sample(b, len(b))
        for t, j in enumerate(rng.sample(a, len(a))):
            deps[users[t % len(b)]].add(j)
    for b in layer:                                   # coupling: a few more, from anywhere earlier
        for i in b:
            others = [j for j in range(b.start) if j not in deps[i]]
            deps[i].update(rng.sample(others, min(k.coupling, len(others))))
    return tuple(tuple(sorted(d)) for d in deps)


def measures(deps: tuple[tuple[int, ...], ...]) -> dict:
    """What the graph really looks like, logged beside the knobs."""
    level: list[int] = []
    for d in deps:
        level.append(1 + max((level[j] for j in d), default=0))
    return {"nodes": len(deps), "depth": max(level), "max_width": max(level.count(v) for v in set(level)),
            "edges": sum(map(len, deps)), "mean_deps": sum(map(len, deps)) / len(deps), "max_deps": max(map(len, deps)),
            "critical_path_share": max(level) / len(deps)}


def ancestors(deps: tuple[tuple[int, ...], ...], i: int) -> set[int]:
    out: set[int] = set()
    todo = list(deps[i])
    while todo:
        j = todo.pop()
        if j not in out:
            out.add(j); todo += deps[j]
    return out
