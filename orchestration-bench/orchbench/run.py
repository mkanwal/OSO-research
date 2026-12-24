"""One run, and a whole experiment of them."""
import asyncio
import hashlib
import json
import traceback
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path
from typing import Callable, Iterator

from orchbench import store
from orchbench.box import SLOTS
from orchbench.clock import run_real, run_virtual
from orchbench.config import Experiment, Ladder, load_experiment, load_ladder, seed_for
from orchbench.ctx import Ctx, Meter, RunawaySetup, Stopped, passes
from orchbench.graph import measures
from orchbench.money import Account, PriceSheet, dollars
from orchbench.setups import make_setup
from orchbench.types import (WHOLE, Check, Domain, Files, HarnessFault, ModelClient, RunResult, RunSpec, Task)

RUNS = Path("runs")
SIMULATED = ("sim", "script")            # clients that run on the jumping clock
VOIDS = 3                                # a run that is void this often stays empty

# ---- one run ---------------------------------------------------------------------------------


class Log:
    """One event per line. Texts are stored once, by their hash, in `texts` beside the log folder."""

    def __init__(self, folder: Path | None, run_id: str):
        self.file, self.n = None, 0
        if folder is not None:
            folder.mkdir(parents=True, exist_ok=True)
            self.texts = folder.parent / "texts"
            self.file = open(folder / f"{run_id}.jsonl", "w")

    def write(self, event: str, now: float, **fields) -> None:
        if self.file:
            self.n += 1
            self.file.write(json.dumps({"n": self.n, "t": now, "e": event, **fields}, default=str) + "\n")
            self.file.flush()

    def text(self, text: str) -> str:
        if not self.file:
            return ""
        data = text.encode(errors="surrogatepass")
        sha = hashlib.sha256(data).hexdigest()
        if not (self.texts / sha).exists():
            store.write_bytes(self.texts / sha, data)
        return sha

    def close(self) -> None:
        if self.file:
            self.file.close()


@lru_cache
def code_sha() -> str:
    files = sorted(f for f in Path(__file__).parent.rglob("*") if f.suffix in (".py", ".sh", ".lean"))
    return hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()


_checked: dict[tuple, Check] = {}        # simulated runs only: in real runs it would shorten later runs


def _judge(domain: Domain, task: Task, task_sha: str, reveal: str, virtual: bool) -> Callable[[str, Files, str], Check]:
    if not virtual:
        return lambda goal, files, level: domain.check(task, goal, files, level, reveal)

    def judge(goal: str, files: Files, level: str) -> Check:
        key = (domain, task_sha, goal, reveal, level, tuple(files.items()) if goal == WHOLE else files.get(goal))
        if key not in _checked:
            if len(_checked) >= 5000:
                _checked.clear()
            _checked[key] = domain.check(task, goal, files, level, reveal)
        return _checked[key]

    return judge


def run_one(spec: RunSpec, task: Task, domain: Domain, client: ModelClient, prices: PriceSheet,
            log_dir: Path | None, virtual: bool) -> RunResult:
    """Writes `log_dir`/<run_id>.jsonl, and the texts to the folder `texts` beside `log_dir`. None: no log."""
    log = Log(log_dir and Path(log_dir), spec.run_id)
    try:
        return (run_virtual if virtual else run_real)(_run(spec, task, domain, client, prices, log, virtual))
    finally:
        log.close()


async def _run(spec: RunSpec, task: Task, domain: Domain, client: ModelClient, prices: PriceSheet, log: Log,
               virtual: bool) -> RunResult:
    reveal, names = spec.settings.reveal, [n.name for n in task.nodes]
    task_sha = hashlib.sha256(store.task_text(task).encode()).hexdigest()
    # agents see an id that says nothing: ours tells the number of steps and the kind of ladder
    view = replace(domain.view(task, reveal), task_id=hashlib.sha256(task.id.encode()).hexdigest()[:8])
    m = Meter(spec, view, client, prices, log, _judge(domain, task, task_sha, reveal, virtual), domain.check_limit_s)
    m.write("start", spec=asdict(spec), price_sha=prices.sha256, code_sha=code_sha(), task_sha=task_sha,
            graph=measures(tuple(tuple(names.index(d) for d in n.deps) for n in task.nodes)))
    root = Ctx(m, "root", Account(dollars(spec.budget_usd)))
    broke = False
    try:
        await make_setup(spec.setup_args).run(root)
    except Stopped:
        pass
    except HarnessFault as e:
        m.fail(str(e))
    except (Exception, RunawaySetup):
        broke = True
        m.write("note", kind="setup_error", data={"text": traceback.format_exc()})
    root.closed = True                                 # work the setup started and forgot: no new calls, and wait
    if left := asyncio.all_tasks() - {asyncio.current_task()}:
        await asyncio.wait(left)
    wall_s = m.now()

    final, ceiling = Check(False, "not checked"), False
    try:
        if not m.fault:
            final, ceiling = await _final(m, root)
        for (piece, text), info in m.passed.items():
            stands = root.answer.get(piece) == text
            m.write("result", piece=piece, sha=m.text(text), **info, in_final=stands,
                    used_in_final=stands and piece in final.used)
    except HarnessFault:
        pass                                           # m.fault says what
    stop = (m.fault or ("setup_error" if broke else "done" if passes(root) else m.stop or "gave_up"))
    result = RunResult(
        run_id=spec.run_id, setup=spec.setup, budget_usd=spec.budget_usd, domain=task.domain, kind=task.kind,
        reveal=reveal, steps=task.steps, task_id=task.id,
        status="void" if m.fault else "finished" if final.ok and not broke else "failed", stop=stop,
        ceiling=ceiling, spent=root.account.spent, unspent_refused=m.unspent, usage=m.usage, wall_s=wall_s,
        steps_standing=len(set(final.matched.values())))
    m.write("end", **asdict(result))
    return result


async def _final(m: Meter, root: Ctx) -> tuple[Check, bool]:
    """The final check of the root's answer, and whether any answer passes. Never shown to a setup."""
    checks: list[tuple[Files, Check]] = []
    todo = [root]
    while todo:
        ctx = todo.pop(0)
        todo += ctx.children
        if ctx is root or "target" in ctx.answer and ctx.answer not in [a for a, _ in checks]:
            c, _ = await m.look(WHOLE, ctx.answer, "final", ctx.name)
            checks.append((ctx.answer, c))
            for piece, node in c.matched.items():      # a visible check of hidden steps may not know
                if info := m.passed.get((piece, ctx.answer[piece])):
                    info["matched"] = node
    return checks[0][1], any(c.ok for _, c in checks)

# ---- an experiment ---------------------------------------------------------------------------


def make_client(exp: Experiment, task: Task, seed: int) -> ModelClient:
    kind, args = exp.client["kind"], {k: v for k, v in exp.client.items() if k != "kind"}
    if kind == "script":
        from orchbench.toy import Script
        return Script(task, seed=seed, **args)
    if kind == "sim":
        from orchbench.sim import SimClient, load_profiles
        return SimClient(task, load_profiles(args["profiles"]), seed)
    raise ValueError(f"no client of kind {kind!r}")


@dataclass(frozen=True)
class Cell:
    """One setup on one ladder at one budget."""
    setup: str
    ladder: Path
    budget: str


def wanted(exp: Experiment, ladder: Ladder, choose) -> Iterator[list[tuple[int, int]]]:
    """The runs of one cell, a batch of (steps, index) at a time. It is sent the status of each, so the same
    results always lead to the same next batch."""
    steps = [k.nodes for k in ladder.rungs]
    used = [max(exp.min_runs, exp.cost_runs if s in exp.cost_steps else 0) for s in steps]
    wins, runs = [0] * len(steps), [0] * len(steps)
    batch = [(s, i) for s, n in zip(steps, used) for i in range(n)]
    left = exp.extra_runs
    while True:
        for (s, _), status in zip(batch, (yield batch)):
            runs[steps.index(s)] += status != "void"
            wins[steps.index(s)] += status == "finished"
        if not left:
            return
        rung, size = int(choose(steps, wins, runs)), min(exp.batch, left)
        batch = [(steps[rung], used[rung] + i) for i in range(size)]
        used[rung] += size
        left -= size


def run_id_of(cell: Cell, steps: int, index: int) -> str:
    return f"{cell.setup}__{cell.budget}__{store.task_path(cell.ladder, steps, index).stem}"


def run_sound(path: Path, cell: Cell, steps: int, index: int) -> list[RunResult]:
    """One run of an experiment, done again under a new id while it is void. All attempts are returned. Logs of
    earlier attempts, cut off before their result was written, go to the folder `stopped`: they may have cost money."""
    exp = load_experiment(path)
    task = store.load_task(store.task_path(cell.ladder, steps, index))
    first, out = run_id_of(cell, steps, index), []
    ids = [first, *(f"{first}.r{n}" for n in range(2, VOIDS + 1))]
    for old in (path.parent / "logs" / f"{run_id}.jsonl" for run_id in ids):
        if old.exists():
            aside = path.parent / "stopped" / f"{old.stem}.{old.stat().st_mtime_ns}.jsonl"
            aside.parent.mkdir(exist_ok=True)
            old.replace(aside)
    for run_id in ids:
        seed = seed_for(exp.seed, run_id)
        spec = RunSpec(run_id, cell.setup, exp.setups[cell.setup], task.id, cell.budget, exp.settings, seed)
        out.append(run_one(spec, task, store.get_domain(task.domain), make_client(exp, task, seed),
                           PriceSheet(exp.prices), path.parent / "logs", exp.client["kind"] in SIMULATED))
        if out[-1].status != "void":
            break
    return out


def finished(results: Path) -> dict[str, str]:
    """Run id -> status of its last attempt. A run cut off while its results were written is removed: it is done again."""
    runs: dict[str, list[tuple[str, str]]] = {}
    text = results.read_text() if results.exists() else ""
    for line in text.splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        runs.setdefault(f"{r['setup']}__{r['budget_usd']}__{r['task_id']}", []).append((line, r["status"]))
    whole = {k: v for k, v in runs.items() if v[-1][1] != "void" or len(v) == VOIDS}
    kept = "".join(line + "\n" for v in whole.values() for line, _ in v)
    if len(kept) != len(text):
        store.write_bytes(results, kept.encode())
    return {k: v[-1][1] for k, v in whole.items()}


def run_experiment(path: Path, jobs: int = 1, choose=None) -> Path:
    """Runs what is not done yet and returns runs/<name>. `choose`(steps, wins, runs) -> index of the rung to
    add runs to; None = score.next_rung."""
    path = Path(path)
    exp = load_experiment(path)
    if exp.client["kind"] not in SIMULATED and (jobs > 1 or exp.settings.max_parallel > SLOTS):
        raise ValueError(f"with real models use jobs 1 and max_parallel up to {SLOTS}: our own queue would count as "
                         f"a setup's time")
    if choose is None and exp.extra_runs:
        from orchbench.score import next_rung as choose
    folder = RUNS / exp.name
    copy = folder / "experiment.json"
    if copy.exists() and copy.read_bytes() != path.read_bytes():
        raise ValueError(f"{folder} holds another experiment of this name; rename this one or move that away")
    store.write_bytes(copy, path.read_bytes())
    done = finished(folder / "results.jsonl")

    plans = {Cell(setup, Path(p), budget): wanted(exp, load_ladder(p), choose)
             for budget in exp.budgets_usd for p in exp.ladders for setup in exp.setups}
    batches = {cell: next(plan) for cell, plan in plans.items()}
    pool = ProcessPoolExecutor(jobs, mp_context=get_context("fork")) if jobs > 1 else None
    each = pool.map if pool else map                   # both give results in order, so `jobs` changes nothing
    try:
        while batches:
            todo = [(cell, s, i) for cell, batch in batches.items() for s, i in batch
                    if run_id_of(cell, s, i) not in done]
            for ladder in map(Path, exp.ladders):
                store.make_tasks(ladder, list(dict.fromkeys((s, i) for c, s, i in todo if c.ladder == ladder)), each)
            if todo:
                with open(folder / "results.jsonl", "a") as f:
                    for run, results in zip(todo, each(run_sound, [copy] * len(todo), *zip(*todo))):
                        f.write("".join(json.dumps(asdict(r)) + "\n" for r in results))
                        f.flush()
                        done[run_id_of(*run)] = results[-1].status
            following = {}
            for cell, batch in batches.items():
                try:
                    following[cell] = plans[cell].send([done[run_id_of(cell, s, i)] for s, i in batch])
                except StopIteration:
                    pass
            batches = following
    finally:
        if pool:
            pool.shutdown(cancel_futures=True)
    return folder
