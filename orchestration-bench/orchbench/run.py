"""One run, and a whole experiment of them."""
import asyncio
import ctypes
import fcntl
import hashlib
import json
import os
import signal
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict, dataclass, fields, replace
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path
from typing import Callable, Iterator

from orchbench import store
from orchbench.box import SLOTS
from orchbench.clock import run_real, run_virtual
from orchbench.config import Experiment, Ladder, files_sha, load_experiment, load_ladder, seed_for
from orchbench.ctx import Ctx, Meter, Stopped, passes
from orchbench.graph import measures
from orchbench.money import Account, PriceSheet, dollars
from orchbench.setups import make_setup
from orchbench.types import (WHOLE, Check, Domain, Files, HarnessFault, ModelClient, RunResult, RunSpec, Task,
                             Usage)

RUNS = Path("runs")
SIMULATED = ("sim", "script")            # clients that run on the jumping clock
VOIDS = 3                                # a run that is void this often stays empty
GRACE_S = 3600.0                         # past the time limit no work starts; what goes on this much longer never ends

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
    # agents see an id that says nothing: ours tells the number of steps and the kind of ladder, and so would its
    # hash to one who tries all names
    view = replace(domain.view(task, reveal), task_id=task_sha[:8])
    m = Meter(spec, view, client, prices, log, _judge(domain, task, task_sha, reveal, virtual), domain.check_limit_s)
    m.write("start", spec=asdict(spec), price_sha=prices.sha256, code_sha=code_sha(), task_sha=task_sha,
            check_limit_s=domain.check_limit_s,
            graph=measures(tuple(tuple(names.index(d) for d in n.deps) for n in task.nodes)))
    root = Ctx(m, "root", Account(dollars(spec.budget_usd)))
    broke = await _play(m, root)
    if broke:
        m.write("note", kind="setup_error", data={"text": broke})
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
    m.write("end", **asdict(result), calls=m.calls, checks=m.checks)
    return result


async def _play(m: Meter, root: Ctx) -> str:
    """Runs the setup until it, and all it started, has ended. Returns what broke in it, or ""."""
    async def play():
        await make_setup(m.spec.setup_args).run(root)

    me, setup, broke = asyncio.current_task(), asyncio.create_task(play()), ""
    await asyncio.wait({setup}, timeout=m.settings.wall_limit_s + GRACE_S)
    root.closed = True                                 # work the setup started and forgot: no new calls, and wait
    if setup.done():
        try:
            setup.result()
        except BaseException as e:                     # RunawaySetup, CancelledError and groups of errors as well
            if not (m.fault or _only_stopped(e)):      # a HarnessFault of the setup's own making is an error like any
                broke = traceback.format_exc()
        try:
            async with asyncio.timeout(GRACE_S):
                while left := asyncio.all_tasks() - {me}:
                    await asyncio.wait(left)
        except TimeoutError:
            pass
    if left := asyncio.all_tasks() - {me}:
        broke = broke or "the setup, or work that it started, did not end"
        if left & m.flights:
            m.broke(TimeoutError("a call or check did not end"))
        for t in left:
            t.cancel()
        await asyncio.wait(left, timeout=1.0)
    return broke


def _only_stopped(e: BaseException) -> bool:
    """A refusal, or a group of nothing else, as asyncio.TaskGroup raises it."""
    return isinstance(e, Stopped) or isinstance(e, BaseExceptionGroup) and all(map(_only_stopped, e.exceptions))


async def _final(m: Meter, root: Ctx) -> tuple[Check, bool]:
    """The final check of the root's answer, and whether any answer passes. Never shown to a setup."""
    checks: list[tuple[Files, Check]] = []
    todo = [root]
    while todo:
        ctx = todo.pop(0)
        todo += ctx.children
        if ctx is root or "target" in ctx.answer and ctx.answer not in [a for a, _ in checks]:
            c, *_ = await m.look(WHOLE, ctx.answer, "final", ctx.name)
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


def repeat(path: Path, setup: str, budget: str, task: Task, run_id: str, log_dir: Path) -> RunResult:
    """The run of this id as the experiment file asks for it. With simulated agents it always goes the same way."""
    exp = load_experiment(path)
    seed = seed_for(exp.seed, run_id)
    spec = RunSpec(run_id, setup, exp.setups[setup], task.id, budget, exp.settings, seed, files_sha(path))
    return run_one(spec, task, store.get_domain(task.domain), make_client(exp, task, seed), PriceSheet(exp.prices),
                   log_dir, exp.client["kind"] in SIMULATED)


def logged(log: Path) -> RunResult | None:
    """The result at the end of a log, if the run went that far."""
    try:
        end = json.loads(log.read_text().splitlines()[-1])
        if end["e"] == "end":
            return RunResult(**{f.name: end[f.name] for f in fields(RunResult)} | {"usage": Usage(**end["usage"])})
    except (OSError, ValueError, LookupError, TypeError):
        pass
    return None


def run_sound(path: Path, cell: Cell, steps: int, index: int) -> list[RunResult]:
    """One run of an experiment, done again under a new id while it is void. All attempts are returned. An attempt
    whose log is complete is never repeated. Logs of attempts that were cut off go to the folder `stopped`: they may
    have cost money."""
    task = store.load_task(store.task_path(cell.ladder, steps, index))
    first, out = run_id_of(cell, steps, index), []
    ids = [first, *(f"{first}.r{n}" for n in range(2, VOIDS + 1))]
    for run_id in ids:
        log, over = path.parent / "logs" / f"{run_id}.jsonl", bool(out) and out[-1].status != "void"
        if not over and (old := logged(log)):
            out.append(old)
            continue
        if log.exists():
            aside = path.parent / "stopped" / f"{log.stem}.{log.stat().st_mtime_ns}.jsonl"
            aside.parent.mkdir(exist_ok=True)
            log.replace(aside)
        if not over:
            out.append(repeat(path, cell.setup, cell.budget, task, run_id, log.parent))
    return out


def versions(folder: Path) -> set[tuple[str, str]]:
    """What the runs in this folder were made with: our code, and the experiment with the files it names."""
    found = set()
    for log in (folder / "logs").glob("*.jsonl"):
        if logged(log):
            with open(log) as f:
                start = json.loads(f.readline())
                found.add((start.get("code_sha"), start["spec"].get("experiment")))
    return found


def check_again(folder: Path) -> list[str]:
    """Does once more what can be done again, and returns what came out differently: with simulated agents every run,
    otherwise every final check, on the stored texts."""
    folder, bad = Path(folder), []
    exp = load_experiment(folder / "experiment.json")
    ladders = {(rungs.domain, rungs.kind): Path(p) for p in exp.ladders for rungs in [load_ladder(p)]}
    for r in map(json.loads, (folder / "results.jsonl").read_text().splitlines()):
        task = store.load_task(store.TASKS / ladders[r["domain"], r["kind"]].stem / f"{r['task_id']}.json")
        log = read_log(folder / "logs" / f"{r['run_id']}.jsonl")
        if exp.client["kind"] in SIMULATED and r["status"] != "void":            # what broke then need not break now
            with tempfile.TemporaryDirectory() as again:
                repeat(folder / "experiment.json", r["setup"], r["budget_usd"], task, r["run_id"], Path(again, "logs"))
                new = read_log(Path(again, "logs", f"{r['run_id']}.jsonl"))
            older = log[0]["code_sha"] != new[0]["code_sha"]
            log[0]["code_sha"] = new[0]["code_sha"]                              # it may go the same way all the same
            if log != new:
                line = next((i for i, (a, b) in enumerate(zip(log, new), 1) if a != b), min(len(log), len(new)) + 1)
                bad.append(f"{r['run_id']}: done again, it goes another way from line {line} of its log"
                           + " (our code has changed since)" * older)
            continue
        for e in log:
            if e["e"] == "check" and e["level"] == "final" and not e["why"].startswith("fault"):
                files = {n: (folder / "texts" / sha).read_bytes().decode(errors="surrogatepass")
                         for n, (sha, _) in e["pieces"].items()}
                c = store.get_domain(r["domain"]).check(task, WHOLE, files, "final", exp.settings.reveal)
                if [c.ok, c.why, c.matched] != [e["ok"], e["why"], e["matched"]]:
                    bad.append(f"{r['run_id']}: the final check of {e['by']} said {e['why']}, and now says {c.why}")
    return bad


def read_log(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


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


@contextmanager
def alone(folder: Path):
    """Holds the folder for this program and its helpers. Those of one that was just killed may need a moment to end."""
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "lock", "w") as lock:
        for left in reversed(range(50)):
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if not left:
                    raise ValueError(f"{folder}: this experiment is running already") from None
                time.sleep(0.1)
        yield


def end_with(parent: int) -> None:
    """For a helper: when the program that started it is killed, so is this one."""
    ctypes.CDLL(None).prctl(1, signal.SIGKILL)         # PR_SET_PDEATHSIG
    if os.getppid() != parent:
        os._exit(1)


def run_experiment(path: Path, jobs: int = 1, choose=None) -> Path:
    """Runs what is not done yet and returns runs/<name>. `choose`(steps, wins, runs) -> index of the rung to
    add runs to; None = score.next_rung."""
    with alone(RUNS / load_experiment(path).name):
        return _run_experiment(Path(path), jobs, choose)


def _run_experiment(path: Path, jobs: int, choose) -> Path:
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
    mixed = versions(folder) - {(code_sha(), files_sha(copy))}

    plans = {Cell(setup, Path(p), budget): wanted(exp, load_ladder(p), choose)
             for budget in exp.budgets_usd for p in exp.ladders for setup in exp.setups}
    batches = {cell: next(plan) for cell, plan in plans.items()}
    pool = (ProcessPoolExecutor(jobs, get_context("fork"), initializer=end_with, initargs=(os.getpid(),))
            if jobs > 1 else None)
    each = pool.map if pool else map                   # both give results in order, so `jobs` changes nothing
    try:
        while batches:
            todo = [(cell, s, i) for cell, batch in batches.items() for s, i in batch
                    if run_id_of(cell, s, i) not in done]
            if todo and mixed:
                raise ValueError(f"{folder} was begun with another version of our code, or of the prices, ladders or "
                                 f"profiles; go on with that one, or move the folder away and start again")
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
