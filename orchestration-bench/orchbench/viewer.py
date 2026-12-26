"""The export for the race page: scored run folders -> the data files the page loads, and the page beside them.

Each folder is one set of the page: the practice run, runs on real tasks (code or Lean), whose texts it can show, or a
practice world (then the folder holds `world.json`)."""
import hashlib
import json
import re
import shutil
from collections import Counter
from fractions import Fraction
from pathlib import Path

from orchbench import report, store
from orchbench.config import load_ladder
from orchbench.money import dollars
from orchbench.practice import PICK
from orchbench.run import read_log

HERE = Path(__file__).parent.parent
NOTES = HERE / "configs" / "world-notes.json"             # what we say of each practice world
SET_NOTES = HERE / "configs" / "set-notes.json"           # what we say of each set of runs on real tasks
SETS = {"code": "Coding tasks", "code-given": "Coding tasks, steps given",       # those sets, in showing order
        "lean": "Lean proofs", "lean-given": "Lean proofs, steps given"}
MADE = ("No model wrote this. A simulated agent hands in the task's own answer for a step, or one of the wrong "
        "versions made with the task.")
KEY = 12                                                  # hex digits of a text's hash that name it on the page
COUNTS = {2: "two", 3: "three", 4: "four", 5: "five"}      # of setups, in words
LARGE = 1_000_000                                         # bytes; a data file above it is named
FIRST = ("single", "manager", "best_of_3")                # shown in this order, before a set's other setups
RACERS = ("single", "manager", "best_of")                 # the kinds that race; of each, the first setup

RIGHT, LOOKS_RIGHT, WRONG = 1, 2, 3                       # the state of a step; the page itself makes a 4 of some
RESTS = 5                                                 # right by itself, but a step it builds on is wrong or missing
ENDINGS = {("failed", "done"): 1, ("failed", "money"): 2}     # outcome codes; 0 finished, 3 anything else
ROLES = {"solver": "solver", "boss": "manager", "worker": "worker", "picker": "picker"}     # by an agent's own name

# How a sentence names a side of `expect`, and what it says for each relation.
SIDES = {"single": "the single agent", "manager": "the manager with workers", "best_of_3": "the three separate tries",
         "single_clears_memory": "the single agent that clears its memory",
         "best_of_3 (checker's pick)": "the checker's pick among the three tries"}
PLANTED = {">": "{} should finish longer tasks than {}", "not above": "{} should not finish longer tasks than {}",
           "close to": "{} and {} should finish tasks of about the same length",
           "> on short tasks": "{} should finish more of the short tasks than {}"}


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
    pieces differ in the next check or proposal of the same context. With the steps given, a check names its step: then
    they are the steps of all checks up to the context's next call, changed or not."""
    targets, waiting, held, answered = {}, {}, {}, set()        # answered: contexts whose waiting calls have a step
    for e in log:
        if e["e"] == "call":
            targets[e["call"]] = []
            named = re.search(r"/r\d+-([^/]+)", e["agent"])
            if e["kind"] != "solve":
                continue
            if named and named[1] in steps:
                targets[e["call"]] = [steps[named[1]]]
            else:
                context = e["agent"].rsplit("/", 1)[0]
                if context in answered:
                    answered.remove(context)
                    del waiting[context]
                waiting.setdefault(context, []).append(e["call"])
        elif e["e"] == "propose" or e["e"] == "check" and e["level"] == "visible":
            context = e["ctx"] if e["e"] == "propose" else e["by"].rsplit("/", 1)[0]
            pieces = {n: v if e["e"] == "propose" else v[0] for n, v in e["pieces"].items()}
            before = held.setdefault(context, {})
            changed = sorted(steps[n] for n, sha in pieces.items() if n in steps and before.get(n) != sha)
            before.update(pieces)
            if e["e"] == "check" and e.get("goal") in steps and context in waiting:
                answered.add(context)
                for call in waiting[context]:
                    targets[call] = sorted({*targets[call], steps[e["goal"]]})
            elif context not in answered:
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


def resting(nodes: list[tuple[str, list[str]]], held: dict[str, str], answers: dict[str, str]) -> list[str]:
    """The steps whose piece, of those `held` (step -> hash), is the task's own answer, but which build, directly or
    through other steps, on one that is wrong or missing: right by themselves only."""
    builds = dict(nodes)

    def sound(name):
        return held.get(name) == answers[name] and all(map(sound, builds[name]))

    return [n for n, _ in nodes if held.get(n) == answers[n] and not sound(n)]


def timeline(events: list[dict], nodes: list[tuple[str, list[str]]], setup_args: dict,
             answers: dict[str, str] | None = None) -> dict:
    """A run's log, with the steps of its task and the arguments of its setup -> what the page replays. `answers`: step
    -> hash of the task's own text for it, in a set that shows texts; the timeline then has `texts`, `asked` and `asker`,
    the agent that was asked it."""
    start, end = events[0], events[-1]
    steps = {name: i for i, (name, _) in enumerate(nodes)}
    agents = agents_of(events, setup_args)
    agent = {a["id"]: i for i, a in enumerate(agents)}
    targets = targets_of(events, steps)
    handed = handed_of(events, setup_args)
    states, unplaced, passed, ev = {}, set(), set(), []
    fuses = fuses_of(start["spec"]["budget_usd"], setup_args)
    unjudged = set(range(len(fuses)))                         # the tries that no final check has judged
    texts = [[[] for _ in steps] for _ in fuses]              # of each try, of each step: [from when, hash]

    def stand(scope: int, t: float, pieces: dict[str, str]) -> None:
        for step, sha in pieces.items():
            stood = texts[scope][steps[step]]
            if not stood or stood[-1][1] != sha:
                stood.append([t, sha])

    def judged(name: str, sha: str, status: str, e: dict) -> int:
        """The state a check gives a piece. The checks an agent can see need not say in `matched` what they know of
        it: there a piece they call `ok` is right if it is the task's own, as the toy checker has it. The final check
        matches a piece only if what it builds on is right too, so the task's own can be left unmatched."""
        own, final = bool(answers) and answers[name] == sha, e["level"] == "final"
        if status == "ok" and (name in e["matched"] or own and not final):
            return RIGHT
        if own and final:
            return RESTS
        return LOOKS_RIGHT if status == "ok" else WRONG

    for e in events:
        if e["e"] == "call":
            ev.append(["c", e["t0"], e["t1"], agent[e["agent"]], e["cost"] / 1e12, targets[e["call"]]])
        elif e["e"] == "refused":
            left = e["left"] / 1e12 if "left" in e else None          # a prompt too long to read says no money
            ev.append(["r", e["t"], agent[e["agent"]], left])
        elif e["e"] == "propose":
            unplaced |= e["pieces"].keys() - steps.keys()
            if e["ctx"] != "root" or setup_args["kind"] != "best_of":        # that root only chooses among its tries
                stand(try_of(e["ctx"], setup_args) or 0, e["t"], {n: x for n, x in e["pieces"].items() if n in steps})
        elif e["e"] == "check":
            unplaced |= e["pieces"].keys() - steps.keys()
            by, final, own = e["by"], e["level"] == "final", try_of(e["by"], setup_args)
            found = {steps[n]: judged(n, sha, status, e) for n, (sha, status) in e["pieces"].items() if n in steps}
            scopes = [own or 0]
            if by == "root" and setup_args["kind"] == "best_of":      # of the answer handed in
                scopes = handed or [0]
                found = found if handed else {}
            elif final and by != "root" and by != f"root/try{(own or 0) + 1}":
                found = {}                                            # a worker's answer, never handed in
            if final and found:
                unjudged -= set(scopes)
            for scope in scopes:
                state = states.setdefault(scope, {})
                changed = [[node, s] for node, s in sorted(found.items()) if state.get(node) != s]
                state.update(found)
                stand(scope, e["t"], {n: sha for n, (sha, _) in e["pieces"].items() if steps.get(n) in found})
                ev.append(["k", e["t"], agent[by], scope, final, e["ok"], changed])
                if final and e["ok"] and (own is not None or scope in handed):
                    passed.add(scope)
    for scope in sorted(unjudged) if answers else []:
        rest = resting(nodes, {n: stood[-1][1] for n, stood in zip(steps, texts[scope]) if stood}, answers)
        if rest:                            # said when the lane ends, by the try itself, as a check that is not final
            name = f"root/try{scope + 1}" if len(fuses) > 1 else "root"
            if name not in agent:
                agent[name] = len(agents)
                agents.append({"id": name, "role": "ctx", "try": try_of(name, setup_args)})
            ev.append(["k", end["wall_s"], agent[name], scope, False, False, [[steps[n], RESTS] for n in rest]])
    first = min((e for e in events if e["e"] == "call"), key=lambda e: e["call"], default={"prompt_sha": None})
    shown = {} if answers is None else {"texts": texts, "asked": first["prompt_sha"], "asker": agent.get(first.get("agent"))}
    return {
        "run": start["spec"]["run_id"], "cap": dollars(start["spec"]["budget_usd"]) / 1e12,
        "spent": end["spent"] / 1e12, "wall": end["wall_s"],
        "outcome": 0 if end["status"] == "finished" else ENDINGS.get((end["status"], end["stop"]), 3),
        "status": end["status"], "stop": end["stop"], "standing": end["steps_standing"],
        "unplaced": len(unplaced), "agents": agents, "fuses": fuses,
        # where the answer handed in passed, its own try: the checker would not have picked another
        "handed": handed, "checker": min(passed & set(handed) or passed, default=None),
        "ev": sorted(ev, key=lambda x: x[1]), **shown,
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

    out = {**tl, "cap": money(tl["cap"]), "spent": money(tl["spent"]), "wall": round(tl["wall"], 2),
           "fuses": [money(x) for x in tl["fuses"]], "ev": [event(e) for e in tl["ev"]]}
    if "texts" in tl:
        out["texts"] = [[[[round(t, 2), sha] for t, sha in step] for step in scope] for scope in tl["texts"]]
    return out


def sha_of(text: str) -> str:
    """As a run's log names a text."""
    return hashlib.sha256(text.encode(errors="surrogatepass")).hexdigest()


def named(tl: dict, folder: Path, texts: dict[str, str]) -> dict:
    """A timeline with its texts named by their keys, the first digits of their hashes. Adds each to `texts`: key ->
    text."""
    def key(sha):
        text = (folder / "texts" / sha).read_bytes().decode(errors="surrogatepass")
        if texts.setdefault(sha[:KEY], text) != text:
            raise ValueError(f"{folder}: two different texts of one file share the key {sha[:KEY]!r}")
        return sha[:KEY]

    return {**tl, "texts": [[[[t, key(sha)] for t, sha in step] for step in scope] for scope in tl["texts"]],
            "asked": tl["asked"] and key(tl["asked"])}


def scores_of(cell: dict, levels: list[int]) -> dict:
    """What the page shows of one cell of scores.json, its counts laid out along `levels`."""
    def along(counts):
        by_steps = dict(zip(cell["steps"], counts))
        return [by_steps.get(n, 0) for n in levels]

    def half(fit):                          # "middle": whether the report gives the middle, or the range alone
        return fit and {**{k: fit["half"][k] for k in ("steps", "lo", "hi", "state")},
                        "middle": report.has_middle(fit["half"], cell["steps"])}

    def curve(x, runs):
        return {"wins": along(x["wins"]), "runs": along(runs), "half": half(x["fit"])}

    def scored(x):                          # "ceiling": the checker's pick among the tries, of the same runs
        return curve(x, x["runs"]) | ({"ceiling": curve(x["ceiling"], x["runs"])} if "ceiling" in x else {})

    return {"setups": {s: scored(x) for s, x in cell["setups"].items()},
            "verdicts": {s: v["text"] for s, v in cell["verdicts"].items()},
            "notes": {s: x["notes"] for s, x in cell["setups"].items()},
            # whether the tasks are sound, and whether the page warns of them: where the report opens with the same warning
            "tasks": {**{k: cell["tasks"][k] for k in ("state", "why")}, "warn": cell["tasks"]["state"] == "does not fall"}}


def planted(a: str, relation: str, b: str) -> str:
    """What we set a world up to show, from one entry of its `expect`."""
    for known, given, what in ((PLANTED, relation, "relation"), (SIDES, a, "setup"), (SIDES, b, "setup")):
        if given not in known:
            raise ValueError(f"no words for the {what} {given!r} in what a world is set up to show")
    return f"We set this up so that {PLANTED[relation].format(SIDES[a], SIDES[b])}."


def pair_of(a: str, relation: str, b: str) -> dict:
    """The two setups one entry of `expect` is about; `ceiling`: the side is the checker's pick among its tries."""
    def side(name):
        return {"setup": name.removesuffix(PICK), "ceiling": name.endswith(PICK)}

    return {"a": side(a), "b": side(b), "relation": relation}


def compared(pair: dict, cells: list[dict]) -> bool:
    """Whether the scoring compared the two setups of `pair`: `cells` of scores.json hold a contrast of them. A
    checker's pick is in none."""
    if pair["a"]["ceiling"] or pair["b"]["ceiling"]:
        return False
    two = {pair["a"]["setup"], pair["b"]["setup"]}
    found = {any({c["team"], c["baseline"]} == two for c in cell["contrasts"]) for cell in cells}
    if len(found) > 1:
        raise ValueError(f"the scoring compares {' and '.join(sorted(two))} for one kind of task or budget and not in "
                         f"another")
    return found == {True}


def short_of(pair: dict, index: dict) -> dict:
    """How many runs on the set's short tasks each side of `pair` finished, counted from the rows of its index."""
    if len(index["kinds"]) > 1 or len(index["budgets"]) > 1:
        raise ValueError(f"counts on short tasks need one kind of task and one budget, and {index['name']!r} has "
                         f"{', '.join(index['kinds'])} and ${', $'.join(index['budgets'])}")
    steps = index["levels"][:3]             # three, as `practice.expected` compares the two setups
    ids = [s["id"] for s in index["setups"]]

    def count(side):
        if side["ceiling"]:
            raise ValueError(f"the runs do not say what the checker's pick of {side['setup']!r} finished")
        ends = [r[5] for r in index["runs"] if ids[r[0]] == side["setup"] and index["levels"][r[3]] in steps]
        return {"wins": ends.count(0), "runs": len(ends)}

    return {"steps": steps, "a": count(pair["a"]), "b": count(pair["b"])}


def card_of(world: dict, notes: dict) -> dict:
    """What the page says of a practice world, from its world.json and our notes on all worlds."""
    name = world["name"]
    told = notes.get(name.lower())
    if not told:
        raise ValueError(f"no notes on the world {name!r}")
    if world["note"] and not told.get("changed"):
        raise ValueError(f"the world {name!r} was changed after a first look, and its notes do not say how")
    return {"about": told["about"], "planted": [planted(*x) for x in world["expect"]], "beside": told.get("beside"),
            "changed": told.get("changed"), "note": world["note"], "pairs": [pair_of(*x) for x in world["expect"]]}


def words(items: list, last: str) -> str:
    """"3, 4 or 6", with `last` before the last one."""
    items = [str(x) for x in items]
    return f" {last} ".join(filter(None, (", ".join(items[:-1]), items[-1])))


def info_of(name: str, index: dict) -> dict:
    """What the page says of a set of runs on real tasks: our notes, with the facts counted from its index. `about` leads
    on its card, `more` comes after a press, and `over_scores`, a sentence or None, stands over the scores."""
    told = json.loads(SET_NOTES.read_text())[name]
    each = Counter(tuple(r[:4]) for r in index["runs"]).values()         # runs of a setup, kind, budget and length
    least, most, setups = min(each), max(each), len({r[0] for r in index["runs"]})
    facts = {"steps": words([index["levels"][i] for i in sorted({r[3] for r in index["runs"]})], "or"),
             "budgets": words([f"${x}" for x in index["budgets"]], "and"),
             "runs": f"{least} to {most} runs" if least < most else f"{most} run{'s' * (most > 1)}",
             "all": len(index["runs"]), "setups": f"the {COUNTS.get(setups, setups)} setups" if setups > 1 else "one setup"}
    return {**{part: [x.format(**facts) for x in told[part]] for part in ("about", "more")}, "made": MADE,
            "over_scores": told["over_scores"]}


def real_of(folder: Path) -> str | None:
    """The id of a set of runs on real tasks, or None for any other folder."""
    exp = json.loads((folder / "experiment.json").read_text())
    domain, reveal = load_ladder(exp["ladders"][0]).domain, exp["settings"]["reveal"]
    if domain not in ("code", "lean"):
        return None
    name = domain if reveal == "hidden" else f"{domain}-{reveal}"
    if name not in SETS:
        raise ValueError(f"{folder}: the page has no set for runs on {domain} tasks with the steps {reveal}")
    return name


def cells_of(folder: Path) -> list[dict]:
    return json.loads((folder / "scores.json").read_text())["cells"]


def set_of(folder: Path, shows: bool = False) -> tuple[dict, dict[tuple, dict], dict[tuple, dict]]:
    """A run folder -> its index, and by (kind, budget, steps) its shards and, if it `shows` them, their texts."""
    exp = json.loads((folder / "experiment.json").read_text())
    ladders = {Path(p): load_ladder(p) for p in exp["ladders"]}
    if len({x.domain for x in ladders.values()}) > 1:
        raise ValueError(f"{folder}: the page shows one domain, and this experiment has several")
    stems = {x.kind: p.stem for p, x in ladders.items()}
    setups = [s for s in FIRST if s in exp["setups"]] + [s for s in exp["setups"] if s not in FIRST]
    kinds, budgets = list(stems), exp["budgets_usd"]
    levels = sorted({k.nodes for x in ladders.values() for k in x.rungs})

    # of a run done again after being void, the last attempt
    last = {(r["setup"], r["budget_usd"], r["task_id"]): r for r in read_log(folder / "results.jsonl")}
    marks = False                           # whether a check an agent can see ever called a single step wrong
    rests = False                           # whether a step ever ends right by itself over a wrong or missing one
    runs, cells = [], {}                    # cells: (kind, budget, level) -> task number -> its shard entry
    texts, answers = {}, {}                 # by cell: key -> text; by task: step -> hash of the task's own text
    for r in last.values():
        number = int(r["task_id"].rsplit("-", 1)[1])
        cell = r["kind"], r["budget_usd"], r["steps"]
        tasks = cells.setdefault(cell, {})
        if number not in tasks:
            task = json.loads((store.TASKS / stems[r["kind"]] / f"{r['task_id']}.json").read_text())
            tasks[number] = {"nodes": nodes_of(task), "runs": {}}
            if shows:
                answers[r["task_id"]] = {n: sha_of(x) for n, x in task["reference"].items()}
        log = read_log(folder / "logs" / f"{r['run_id']}.jsonl")
        marks = marks or any(status != "ok" for e in log if e["e"] == "check" and e["level"] == "visible"
                             for _, status in e["pieces"].values())
        tl = rounded(timeline(log, tasks[number]["nodes"], exp["setups"][r["setup"]], answers.get(r["task_id"])))
        if shows:
            tl = named(tl, folder, texts.setdefault(cell, {}))
            rests = rests or any(state == RESTS for e in tl["ev"] if e[0] == "k" for _, state in e[6])
        tasks[number]["runs"][r["setup"]] = tl
        runs.append([setups.index(r["setup"]), kinds.index(r["kind"]), budgets.index(r["budget_usd"]),
                     levels.index(r["steps"]), number, tl["outcome"], tl["standing"], tl["spent"], tl["wall"]])

    firsts = {}
    for s in setups:
        firsts.setdefault(exp["setups"][s]["kind"], s)
    racers = {firsts[k] for k in RACERS if k in firsts}
    shards = {cell: {"tasks": dict(sorted(cells[cell].items()))} for cell in
              sorted(cells, key=lambda c: (kinds.index(c[0]), budgets.index(c[1]), c[2]))}
    reveal = exp["settings"]["reveal"]      # "hidden" or "given": whether agents see the steps
    scored = cells_of(folder)
    for c in scored:
        if c["reveal"] != reveal:
            print(f"scores left out of the page: {exp['name']}, {c['ladder']}, ${c['budget_usd']}, steps {c['reveal']} "
                  f"(the runs have their steps {reveal})")
    return {
        "name": exp["name"], "simulated": exp["client"]["kind"] == "sim",
        "reveal": reveal, "marks": marks, **({"rests": rests} if shows else {}),
        "setups": [{"id": s, "kind": exp["setups"][s]["kind"]} for s in setups],
        "levels": levels, "kinds": kinds, "budgets": budgets, "runs": runs,
        "races": {"|".join(map(str, cell)): [n for n, t in shard["tasks"].items() if racers <= t["runs"].keys()]
                  for cell, shard in shards.items()},
        "scores": {f"{c['ladder'].split()[1]}|{c['budget_usd']}": scores_of(c, levels)
                   for c in scored if c["reveal"] == reveal},
    }, shards, texts


def put(path: Path, key: str, data: dict | list) -> Path:
    """A data file: a script, so that the page also loads it from a local file."""
    text = f"Race.put({json.dumps(key)},{json.dumps(data, separators=(',', ':'))});\n"
    store.write_bytes(path, text.encode())
    return path


def clear(data: Path) -> None:
    """Removes what an earlier export wrote: some of it may have no successor. Its first layout had one set, in
    `data` itself."""
    for folder in (data, *(data / name for name in ("practice", *SETS)), *data.glob("world-*")):
        for old in (folder / "index.js", *folder.glob("race-*.js"), *folder.glob("texts-*.js")):
            old.unlink(missing_ok=True)
        if folder != data and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def export(folders: Path | list[Path], out: Path, page: Path = HERE / "viewer", notes: Path = NOTES) -> dict:
    """Writes `out`/data from scored run folders, a set for each, and copies the page to `out` if there is one. The
    ladders and tasks are found as for a run, from the working folder. The practice run comes first, then the
    runs on real tasks, then the worlds in the order of `notes`. -> how many runs, and files and bytes written, in all
    and per set, and the large files"""
    folders = [folders] if isinstance(folders, (str, Path)) else folders
    if not folders:
        raise ValueError("no run folder to export")
    out, page, told = Path(out), Path(page), json.loads(Path(notes).read_text())
    sets, content = [], {}                  # content: a set's id -> its index, shards and texts
    for folder in map(Path, folders):
        about = folder / "world.json"
        world = json.loads(about.read_text()) if about.exists() else None
        real = None if world else real_of(folder)
        one = ({"id": world["id"], "name": world["name"], "world": card_of(world, told)} if world else
               {"id": real or "practice", "name": SETS.get(real, "Practice run"), "world": None})
        one |= {"group": "worlds" if world else "runs", "info": None}
        if one["id"] in content:
            raise ValueError(f"{folder}: a second set {one['id']}")
        sets.append(one)
        content[one["id"]] = set_of(folder, shows=bool(real))
        if real:
            one["info"] = info_of(real, content[real][0])
        if world:
            index = content[one["id"]][0]
            ran = {s["id"] for s in index["setups"]}
            scored = [c for c in cells_of(folder) if c["reveal"] == index["reveal"]]
            for name in (pair[side]["setup"] for pair in one["world"]["pairs"] for side in "ab"):
                if name not in ran:
                    raise ValueError(f"{folder}: what the world is set up to show names {name!r}, not one of its setups")
            for pair in one["world"]["pairs"]:
                pair["compared"] = compared(pair, scored)
                if pair["relation"] == "> on short tasks":
                    pair["short"] = short_of(pair, index)
    order = ["practice", *SETS, *told]
    sets.sort(key=lambda x: order.index(x["name"].lower() if x["world"] else x["id"]))

    data = out / "data"
    clear(data)
    written, wrote = [put(data / "sets.js", "sets", sets)], {}
    for one in (x["id"] for x in sets):
        index, shards, texts = content[one]
        files = [put(data / one / "index.js", f"{one}|index", index)]
        for cell, shard in shards.items():
            path = data / one / f"race-{'-'.join(map(str, cell))}.js"
            files.append(put(path, "|".join(map(str, (one, *cell))), shard))
        for cell, found in texts.items():
            path = data / one / f"texts-{'-'.join(map(str, cell))}.js"
            files.append(put(path, "|".join(map(str, (one, "texts", *cell))), dict(sorted(found.items()))))
        wrote[one] = {"runs": len(index["runs"]), **size_of(files)}
        written += files
    large = {p.relative_to(out).as_posix(): p.stat().st_size for p in written if p.stat().st_size > LARGE}
    for source in (page / "index.html", page / "style.css", *sorted(page.glob("js/*.js"))):
        if source.is_file():
            target = out / source.relative_to(page)
            target.parent.mkdir(parents=True, exist_ok=True)
            written.append(Path(shutil.copyfile(source, target)))
    return {"runs": sum(x["runs"] for x in wrote.values()), **size_of(written), "sets": wrote, "large": large}


def size_of(files: list[Path]) -> dict:
    return {"files": len(files), "bytes": sum(p.stat().st_size for p in files)}
