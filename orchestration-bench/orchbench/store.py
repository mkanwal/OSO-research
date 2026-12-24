"""Tasks on disk, made once and read by every run. A task file holds the answers and never enters the box."""
import hashlib
import importlib
import json
import os
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path

from orchbench.config import Ladder, load_ladder, seed_for
from orchbench.types import Broken, Domain, Knobs, Node, Task

TASKS = Path("tasks")
ATTEMPTS = 50                      # seeds tried before a task is given up


@lru_cache
def get_domain(name: str) -> Domain:
    if name in ("toy", "toy-quiet"):
        from orchbench.toy import ToyDomain
        return ToyDomain(name)
    if name not in ("code", "lean"):
        raise ValueError(f"no domain {name!r}")
    module = importlib.import_module(f"orchbench.{name}.domain")
    return next(v for v in vars(module).values()
                if isinstance(v, type) and v.__module__ == module.__name__ and getattr(v, "name", None) == name)()


def write_bytes(path: Path, data: bytes) -> None:
    """All of it or nothing, also when two processes write the same file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{os.getpid()}.part")
    part.write_bytes(data)
    part.replace(path)


def task_text(task: Task) -> str:
    return json.dumps(asdict(task), indent=1)


def sha_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_task(task: Task, folder: Path) -> Path:
    path = Path(folder) / f"{task.id}.json"
    write_bytes(path, task_text(task).encode())
    return path


@lru_cache(maxsize=256)
def load_task(path: Path) -> Task:
    d = json.loads(Path(path).read_text())
    return Task(**{**d, "knobs": Knobs(**d["knobs"]),
                   "nodes": tuple(Node(**{**n, "deps": tuple(n["deps"])}) for n in d["nodes"]),
                   "broken": tuple(Broken(**b) for b in d["broken"])})


def task_path(ladder: Path, steps: int, index: int) -> Path:
    rungs = load_ladder(ladder)
    return TASKS / Path(ladder).stem / f"{rungs.domain}-{rungs.kind}-{steps:03d}-{index:04d}.json"


def generator_sha(domain: str) -> str:
    """Of the files that make this domain's tasks."""
    here = Path(__file__).parent
    own = sorted((here / domain).glob("*.py")) if (here / domain).is_dir() else [here / "toy.py"]
    files = [here / "graph.py", *own]
    return hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()


def make_task(ladder: Path, steps: int, index: int) -> dict:
    """Makes one task, redrawing until the domain accepts it. Returns its line for made.json."""
    rungs = load_ladder(ladder)
    domain = get_domain(rungs.domain)
    knobs = next(k for k in rungs.rungs if k.nodes == steps)
    rejected = []
    for attempt in range(ATTEMPTS):
        seed = seed_for(rungs.seed, f"{rungs.kind}/{steps}/{index}/{attempt}")
        task = domain.make(knobs, rungs.kind, seed, index)
        problems = domain.validate(task)
        if not problems:
            path = save_task(task, task_path(ladder, steps, index).parent)
            return {"id": path.stem, "sha": sha_of(path), "seed": seed, "generator": generator_sha(rungs.domain),
                    "shapes": task.private.get("shapes", {}), "rejected": rejected}
        rejected.append({"seed": seed, "why": problems})
    raise RuntimeError(f"{ladder}: no valid task with {steps} steps after {ATTEMPTS} seeds; last: {rejected[-1]}")


def make_tasks(ladder: Path, wanted: list[tuple[int, int]], run=map) -> None:
    """Makes the (steps, index) tasks that are missing. `run`: map, or the map of a process pool."""
    rungs = load_ladder(ladder)
    folder = TASKS / Path(ladder).stem
    record, plan = folder / "made.json", asdict(rungs)
    made = json.loads(record.read_text()) if record.exists() else {"ladder": plan, "tasks": []}
    old = {k["nodes"]: k for k in made["ladder"]["rungs"]}
    if (any(made["ladder"][f] != plan[f] for f in ("domain", "kind", "seed"))
            or any(old.get(k["nodes"], k) != k for k in plan["rungs"])):
        raise ValueError(f"{folder} was made from another version of {ladder}; move it away first")
    if any(t["generator"] != generator_sha(rungs.domain) for t in made["tasks"]):
        raise ValueError(f"{folder} was made by older code; move it away first")
    made["ladder"]["rungs"] = list({**old, **{k["nodes"]: k for k in plan["rungs"]}}.values())
    have = {t["id"]: t.get("sha") for t in made["tasks"]}
    paths = {(s, i): task_path(ladder, s, i) for s, i in wanted}
    missing = [w for w, p in paths.items() if p.stem not in have or not p.exists()]
    for p in (p for w, p in paths.items() if w not in missing):
        if sha_of(p) != have[p.stem]:
            raise ValueError(f"{p} is not as it was made; move it away first")
    for line in run(make_task, [ladder] * len(missing), *zip(*missing)) if missing else []:
        made["tasks"] = [t for t in made["tasks"] if t["id"] != line["id"]] + [line]
        write_bytes(record, json.dumps(made, indent=1).encode())


def make_ladder(ladder: Path, count: int) -> Path:
    """Tasks 0 to count-1 of every rung."""
    make_tasks(ladder, [(k.nodes, i) for k in load_ladder(ladder).rungs for i in range(count)])
    return TASKS / Path(ladder).stem
