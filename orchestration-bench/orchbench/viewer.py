"""The export for the race page: a run folder -> the data files the page loads, and the page beside them."""
import json
import re
import shutil
from fractions import Fraction
from pathlib import Path

from orchbench import report, store
from orchbench.config import load_ladder
from orchbench.money import dollars
from orchbench.run import read_log

HERE = Path(__file__).parent.parent
RACERS = ("single", "manager", "best_of")                 # the kinds that race; of each, the first setup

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
        # where the answer handed in passed, its own try: the checker would not have picked another
        "handed": handed, "checker": min(passed & set(handed) or passed, default=None),
        "ev": sorted(ev, key=lambda x: x[1]),
    }


def rounded(tl: dict) -> dict:
    """A timeline as it is written: times to 0.01 s, dollars to 6 places."""
    def money(x):
        return None if x is None else round(x, 6)

    def event(e):
        if e[0] == "c":
            return ["c", round(e[1], 2), round(e[2], 2), e[3], money(e[4]), e[5]]
        if e[0] == "r":
            return ["r", round(e[1], 2), e[2], money(e[3])]
        return ["k", round(e[1], 2), *e[2:]]

    return {**tl, "cap": money(tl["cap"]), "spent": money(tl["spent"]), "wall": round(tl["wall"], 2),
            "fuses": [money(x) for x in tl["fuses"]], "ev": [event(e) for e in tl["ev"]]}


def scores_of(cell: dict, levels: list[int]) -> dict:
    """What the page shows of one cell of scores.json, its counts laid out along `levels`."""
    def along(counts):
        by_steps = dict(zip(cell["steps"], counts))
        return [by_steps.get(n, 0) for n in levels]

    def half(fit):                          # "middle": whether the report gives the middle, or the range alone
        return fit and {**{k: fit["half"][k] for k in ("steps", "lo", "hi", "state")},
                        "middle": report.has_middle(fit["half"], cell["steps"])}

    return {"setups": {s: {"wins": along(x["wins"]), "runs": along(x["runs"]), "half": half(x["fit"])}
                       for s, x in cell["setups"].items()},
            "verdicts": {s: v["text"] for s, v in cell["verdicts"].items()},
            "notes": {s: x["notes"] for s, x in cell["setups"].items()}}


def put(path: Path, key: str, data: dict) -> None:
    """A data file: a script, so that the page also loads it from a local file."""
    text = f"Race.put({json.dumps(key)},{json.dumps(data, separators=(',', ':'))});\n"
    store.write_bytes(path, text.encode())


def export(folder: Path, out: Path, page: Path = HERE / "viewer") -> dict:
    """Writes `out`/data from a scored run folder, and copies the page to `out` if there is one. The ladders and tasks
    are found as for a run, from the working folder. -> how many runs, and files and bytes written"""
    folder, out, page = Path(folder), Path(out), Path(page)
    exp = json.loads((folder / "experiment.json").read_text())
    results = read_log(folder / "results.jsonl")
    ladders = {Path(p): load_ladder(p) for p in exp["ladders"]}
    if len({x.domain for x in ladders.values()}) > 1:
        raise ValueError(f"{folder}: the page shows one domain, and this experiment has several")
    stems = {x.kind: p.stem for p, x in ladders.items()}
    setups, kinds, budgets = list(exp["setups"]), list(stems), exp["budgets_usd"]
    levels = sorted({k.nodes for x in ladders.values() for k in x.rungs})

    runs, cells = [], {}                    # cells: (kind, budget, level) -> task number -> its shard entry
    for r in results:
        number = int(r["task_id"].rsplit("-", 1)[1])
        tasks = cells.setdefault((r["kind"], r["budget_usd"], r["steps"]), {})
        if number not in tasks:
            task = json.loads((store.TASKS / stems[r["kind"]] / f"{r['task_id']}.json").read_text())
            tasks[number] = {"nodes": nodes_of(task), "runs": {}}
        tl = rounded(timeline(read_log(folder / "logs" / f"{r['run_id']}.jsonl"), tasks[number]["nodes"],
                              exp["setups"][r["setup"]]))
        tasks[number]["runs"][r["setup"]] = tl          # of a run done again after being void, the last attempt
        runs.append([setups.index(r["setup"]), kinds.index(r["kind"]), budgets.index(r["budget_usd"]),
                     levels.index(r["steps"]), number, tl["outcome"], tl["standing"], tl["spent"], tl["wall"]])

    firsts = {}
    for s, args in exp["setups"].items():
        firsts.setdefault(args["kind"], s)
    racers = {firsts[k] for k in RACERS if k in firsts}
    keys = {cell: "|".join(map(str, cell)) for cell in
            sorted(cells, key=lambda c: (kinds.index(c[0]), budgets.index(c[1]), c[2]))}
    reveal = exp["settings"]["reveal"]      # "hidden" or "given": whether agents see the steps
    scored = json.loads((folder / "scores.json").read_text())["cells"]
    for c in scored:
        if c["reveal"] != reveal:
            print(f"scores left out of the page: {c['ladder']}, ${c['budget_usd']}, steps {c['reveal']} "
                  f"(the runs have their steps {reveal})")
    index = {
        "name": exp["name"], "simulated": exp["client"]["kind"] == "sim",
        "reveal": reveal,
        "setups": [{"id": s, "kind": args["kind"]} for s, args in exp["setups"].items()],
        "levels": levels, "kinds": kinds, "budgets": budgets, "runs": runs,
        "races": {key: sorted(n for n, t in cells[cell].items() if racers <= t["runs"].keys())
                  for cell, key in keys.items()},
        "scores": {f"{c['ladder'].split()[1]}|{c['budget_usd']}": scores_of(c, levels)
                   for c in scored if c["reveal"] == reveal},
    }
    for old in (out / "data").glob("race-*.js"):            # of an earlier export: some may have no successor
        old.unlink()
    written = [out / "data" / "index.js"]
    put(written[0], "index", index)
    for cell, key in keys.items():
        written.append(out / "data" / f"race-{'-'.join(map(str, cell))}.js")
        put(written[-1], key, {"tasks": dict(sorted(cells[cell].items()))})
    for source in (page / "index.html", page / "style.css", *sorted(page.glob("js/*.js"))):
        if source.is_file():
            target = out / source.relative_to(page)
            target.parent.mkdir(parents=True, exist_ok=True)
            written.append(Path(shutil.copyfile(source, target)))
    return {"runs": len(runs), "files": len(written), "bytes": sum(p.stat().st_size for p in written)}
