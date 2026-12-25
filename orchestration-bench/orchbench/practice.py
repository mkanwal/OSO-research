"""The practice run: agents of known ability, used to test the measuring before any real model is paid for.

A. real tasks with real checkers   B. toy tasks against exact formulas   C. worlds whose winner is known
D. two copies of one setup         E. how many runs are needed
"""
import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")      # one process per core already; set before numpy loads
import hashlib
import json
import math
import pickle
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass
from functools import cache, partial
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from orchbench import audit, config, report, run, score, store
from orchbench.money import PriceSheet, dollars
from orchbench.score import Fit
from orchbench.sim import Profile, SimClient, load_profiles
from orchbench.types import WHOLE, Files, Knobs, RunResult, RunSpec, Settings, Task, Usage

RUNGS = (3, 4, 6, 9, 13, 19, 28, 40)
RUNG = (RUNGS[-1] / RUNGS[0]) ** (1 / (len(RUNGS) - 1))      # one rung up means this many times the steps
DESIGNS = {"5 per rung": (5, 0), "5 per rung + 40 placed": (5, 40), "100 per rung": (100, 0)}      # (each, extra)
HARDNESS = 2                   # of every toy step, as on the toy ladders
PICK = " (checker's pick)"
COLUMNS = ("finished", "ceiling", "spent", "wall_s", "fresh_in", "cache_write", "cache_read", "output")
BUILD = Path("build/practice")


def falling(per_rung: float) -> Callable[[float], float]:
    """An even curve that crosses 50% at 11 steps, the middle of the ladder."""
    return lambda steps: 1 / (1 + math.exp(per_rung * rungs_between(steps, 11)))


@dataclass(frozen=True)
class Size:
    out: Path
    processes: int
    exact_runs: int            # study B, per case and rung
    exact_rungs: tuple[int, ...]
    truth_runs: int            # study C, per setup and number of steps
    trials: int                # small experiments per curve
    worlds: int                # how many of the worlds
    repeats: tuple[int, ...]   # study E, runs per rung
    cost_repeats: tuple[int, ...]
    slopes: tuple[str, ...]    # of SLOPES
    gaps: tuple[float, ...]    # in rungs
    real: tuple[tuple[str, bool, int], ...]      # study A: configs/practice-<name>.json, steps given?, longest task
    real_runs: int             # per setup, budget and rung


SLOPES = {"0.95^steps (shallow, the headline)": lambda steps: 0.95**steps,
          **{f"log-odds fall {s} per rung": falling(s) for s in (1, 2, 4)}}
FULL = Size(Path("results/practice-2026-12-24-rescored"), 4, 2000, RUNGS, 4000, 1000, 99, (5, 10, 20, 40, 100),
            (5, 10, 20, 40, 80), tuple(SLOPES), (0.5, 1, 2),
            (("toy", False, 40), ("code", False, 9), ("code", True, 9), ("lean", False, 9),
             ("lean", True, 9)), 5)
QUICK = Size(Path("runs/practice-quick"), 4, 100, (4, 13, 40), 100, 25, 1, (5, 20), (5, 20),
             (*SLOPES,)[::2], (1, 2),
             (("toy", False, 9), ("code", False, 4), ("code", True, 4), ("lean", False, 3)), 1)

QUICK_BIAS = 0.3               # rungs added to the bias marks in the quick form


def say(text: str) -> None:
    print(text, flush=True)


def mark(study: str, what: str, got: str, met: bool) -> dict:
    say(f"  [{'met' if met else 'NOT MET'}] {what}: {got}")
    return {"study": study, "mark": what, "got": got, "met": bool(met)}


def no_more_than(limit: float, hits: int, n: int, size: Size) -> bool:
    """The quick run draws too few to judge a share, so it only fails one that is out by 3 standard errors."""
    return hits <= n * limit + (3 * math.sqrt(n * limit * (1 - limit)) if size is QUICK else 0)

# ---- toy runs --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Cell:                    # one setup at one number of steps, each run on a fresh task
    label: str
    setup: dict
    steps: int
    domain: str                # "toy" | "toy-quiet"
    budget_usd: str
    settings: dict
    profile: dict              # the ability of every model in the setup
    prices: str
    runs: int
    seed: int


def loose(steps: int) -> Knobs:
    """The loose ladder's knobs, for any number of steps: the flattest tree with at most 3 parts per join."""
    depth = next(d for d in range(1, 9) if steps <= (3**d - 1) // 2)
    return Knobs(steps, depth, steps, 3, 0, HARDNESS)


def saved(name: str, files: str, inputs, work: Callable):
    """The result of `work`, kept by its inputs and the code in `files` and here, so a stopped practice run goes
    on where it was."""
    code = b"".join((Path(__file__).parent / f"{f}.py").read_bytes() for f in ["practice", *files.split()])
    path = BUILD / "saved" / f"{name}-{hashlib.sha256(code + pickle.dumps(inputs)).hexdigest()[:16]}"
    if not path.exists():
        store.write_bytes(path, pickle.dumps(work()))
    return pickle.loads(path.read_bytes())


def play(cell: Cell) -> np.ndarray:
    """One row of COLUMNS per run."""
    return saved(f"{cell.label}-{cell.steps:03d}",
                 "clock config ctx graph money prompts run setups sim store toy types",
                 (cell, PriceSheet(cell.prices).sha256), lambda: play_all(cell))


def play_all(cell: Cell) -> np.ndarray:
    domain, prices, rows = store.get_domain(cell.domain), PriceSheet(cell.prices), []
    profiles = dict.fromkeys(prices.models, Profile(**cell.profile))
    for i in range(cell.runs):
        task = domain.make(loose(cell.steps), "loose", config.seed_for(cell.seed, f"loose/{cell.steps}/{i}"), i)
        run_id = f"{cell.label}__{cell.budget_usd}__{task.id}"
        spec = RunSpec(run_id, cell.label, cell.setup, task.id, cell.budget_usd, Settings(**cell.settings),
                       config.seed_for(cell.seed, run_id))
        r = run.run_one(spec, task, domain, SimClient(task, profiles, spec.seed), prices, None, True)
        if r.status == "void" or r.stop == "setup_error":
            raise RuntimeError(f"{run_id}: {r.status}, {r.stop}")
        rows.append([r.status == "finished", r.ceiling, r.spent, r.wall_s, *asdict(r.usage).values()])
    return np.array(rows, float)


def results(rows: np.ndarray, cheaper: float = 1) -> list[RunResult]:
    """Rows as scoring wants them, every price divided by `cheaper`."""
    return [RunResult("", "", "", "toy", "loose", "hidden", 0, "", "finished" if r[0] else "failed", "", bool(r[1]),
                      round(r[2] / cheaper), 0, Usage(*map(int, r[4:8])), r[3], 0) for r in rows]

# ---- A: real tasks ---------------------------------------------------------------------------


def shorter(name: str, given: bool, most: int, size: Size) -> Path:
    """An experiment file made from configs/practice-<name>.json, with its ladders cut and, if asked, the steps
    given."""
    exp = json.loads(Path(f"configs/practice-{name}.json").read_text())
    exp["name"] += ("-given" if given else "") + ("-quick" if size is QUICK else "")
    if given:
        exp["purpose"], exp["settings"]["reveal"] = "diagnosis", "given"
    if size is QUICK:
        exp |= {"budgets_usd": [exp["main_budget_usd"]], "extra_runs": 0}
    exp |= {"min_runs": size.real_runs, "cost_runs": max(size.real_runs, exp["cost_runs"] if size is not QUICK else 0),
            "cost_steps": [s for s in exp["cost_steps"] if s <= most]}
    folder = BUILD / f"to-{most}-steps"
    folder.mkdir(parents=True, exist_ok=True)
    for i, path in enumerate(map(Path, exp["ladders"])):
        ladder = json.loads(path.read_text())
        ladder["rungs"] = [r for r in ladder["rungs"] if r["nodes"] <= most]
        exp["ladders"][i] = str(folder / f"{path.stem}-to-{most}.json")
        Path(exp["ladders"][i]).write_text(json.dumps(ladder))
    out = folder / f"{exp['name']}.json"
    out.write_text(json.dumps(exp, indent=1))
    return out


def should_pass(task: Task, goal: str, files: Files, final: bool) -> bool | None:
    """What a check must say about texts the simulator sent. None: not known, as wrong pieces that each slip
    through may or may not do so together."""
    slips = {(b.node, b.text) for b in task.broken if b.passes_visible}
    want = [goal] if goal != WHOLE else [n.name for n in task.nodes]
    bad = [n for n in want if files.get(n) != task.reference[n]]
    if final or any((n, files.get(n)) not in slips for n in bad):
        return not bad
    return True if len(bad) < 2 else None


def should_say(task: Task, goal: str, files: Files, piece: str, final: bool) -> bool | None:
    """Must a check call this piece `ok`? A right one yes, if all it builds on is right too. A wrong one no,
    unless it slips through. None: not known."""
    above: dict[str, set[str]] = {}
    for n in task.nodes:
        above[n.name] = set(n.deps).union(*(above[d] for d in n.deps))
    slips = not final and any((b.node, b.text) == (piece, files[piece]) for b in task.broken if b.passes_visible)
    if files[piece] != task.reference[piece] and not slips:
        return None if task.domain == "code" and goal == WHOLE else False      # hidden code never says which
    rests_on = above[piece] if goal == WHOLE else ()                           # taken for granted for one step
    return True if all(files.get(n) == task.reference[n] for n in rests_on) else None


def compare_with_sent(folder: Path) -> tuple[int, int, list[str]]:
    """Every verdict in the logs, and every status given to a piece, against what the simulator meant to send.
    Returns how many of each were compared, and what differs."""
    exp, checked, wrong = json.loads((folder / "experiment.json").read_text()), [0, 0], []
    text = cache(lambda sha: (folder / "texts" / sha).read_text())
    load = cache(lambda task_id: next(store.load_task(p) for ladder in exp["ladders"]
                                      if (p := store.TASKS / Path(ladder).stem / f"{task_id}.json").exists()))
    for line in (folder / "results.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["status"] == "void":
            continue
        task, answer, seen, given = load(r["task_id"]), {}, [], []
        for e in map(json.loads, (folder / "logs" / f"{r['run_id']}.jsonl").read_text().splitlines()):
            if e["e"] == "propose" and e["ctx"] == "root":
                answer = {n: text(sha) for n, sha in e["pieces"].items()}
            elif e["e"] == "check":
                files = {n: text(sha) for n, (sha, _) in e["pieces"].items()}
                final = e["level"] == "final"
                seen.append((e["goal"], should_pass(task, e["goal"], files, final), e["ok"]))
                given += [(f"{e['goal']}, status of {n}", should_say(task, e["goal"], files, n, final), s == "ok")
                          for n, (_, s) in e["pieces"].items()]
        seen.append(("the run", should_pass(task, WHOLE, answer, True), r["status"] == "finished"))
        for kind, found in enumerate((seen, given)):
            for what, expected, got in found:
                checked[kind] += expected is not None
                if expected not in (None, got):
                    wrong.append(f"{r['run_id']}, {what}: expected {expected}, got {got}")
    return *checked, wrong


def study_a(size: Size) -> dict:
    out, marks = {}, []
    for name, given, most in size.real:
        folder = run.run_experiment(shorter(name, given, most, size), size.processes)
        problems = audit.audit_experiment(folder)
        report.write(folder, score.score_experiment(folder))
        rows = [json.loads(line) for line in (folder / "results.jsonl").read_text().splitlines()]
        verdicts, statuses, wrong = compare_with_sent(folder)
        voids = sum(r["status"] == "void" for r in rows)
        cells = Counter((r["setup"], r["kind"], r["budget_usd"], r["steps"]) for r in rows)
        wins = Counter({c: 0 for c in cells})
        wins.update((r["setup"], r["kind"], r["budget_usd"], r["steps"]) for r in rows if r["status"] == "finished")
        out[folder.name] = {"runs": len(rows), "voids": voids, "audit": problems, "verdicts": verdicts,
                            "statuses": statuses, "wrong": wrong,
                            "finished": [[*c, wins[c], n] for c, n in sorted(cells.items())]}
        marks.append(mark("A", f"{folder.name}: audit clean, no voids, verdicts and piece statuses as sent",
                          f"{len(rows)} runs, {len(problems)} problems, {voids} voids, {len(wrong)} wrong among "
                          f"{verdicts} verdicts and {statuses} statuses",
                          not problems and not voids and not wrong and verdicts > 0 and statuses > 0))
    return {"experiments": out, "marks": marks}

# ---- B: against exact formulas ---------------------------------------------------------------


def at_least(k: int, n: int, p: float) -> float:
    """P(Binomial(n, p) >= k)"""
    if not 0 < p < 1:
        return float(k <= (n if p >= 1 else 0))
    return math.fsum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                              + i * math.log(p) + (n - i) * math.log1p(-p)) for i in range(max(k, 0), n + 1))


def exact_cases(world: dict, size: Size) -> list[tuple]:
    """(what, cell, expected finish rate, the column observed, expected mean calls or None)"""
    who = world["profile"]
    p, slip = 1 / (1 + math.exp(HARDNESS - who["skill"])), world["slip"]
    price = PriceSheet(world["prices"]).models[world["model"]]["output"] * who["out_tokens"]
    n, k = dollars(world["budget_usd"]) // price, world["setups"]["best_of"]["k"]
    e = (1 - p) * slip / (p + (1 - p) * slip)
    cases = []
    for steps in size.exact_rungs:
        def cell(name, **change):
            return Cell(name, world["setups"][name], steps, "toy", **{
                "budget_usd": world["budget_usd"], "settings": world["settings"], "profile": who,
                "prices": world["prices"], "runs": size.exact_runs, "seed": world["seed"]} | change)
        one = 1 - (1 - at_least(steps, n // k, p))**k
        rich = {"budget_usd": world["ample_usd"], "profile": who | {"slip": slip}}
        cases += [("single", cell("single"), at_least(steps, n, p), 0,
                   math.fsum(1 - at_least(steps, j, p) for j in range(n))),
                  ("manager", cell("manager"), at_least(steps, n - 1, p), 0, None),
                  ("best of k, own pick", cell("best_of"), one, 0, None),
                  ("best of k, checker's pick", cell("best_of"), one, 1, None),
                  ("single, slips", cell("single", **rich), (1 - e)**steps, 0, None),
                  ("manager, slips", cell("manager", **rich), (1 - e)**steps, 0, None)]
    return cases


def study_b(pool, size: Size) -> dict:
    """Within 3 standard errors. For shares, that is the exact chance of being so far out (0.00135 a side),
    which also holds where nearly all runs pass or fail."""
    world = json.loads(Path("configs/practice-worlds.json").read_text())["exact"]
    cases = exact_cases(world, size)
    who, price = world["profile"], PriceSheet(world["prices"]).models[world["model"]]["output"]
    call = {"dollars": (2, 1e12, who["out_tokens"] * price / 1e12),
            "seconds": (3, 1, who["out_tokens"] / who["tokens_per_s"] + world["settings"]["check_seconds"])}
    rows = []
    cells = {repr(c[1]): c[1] for c in cases}
    played = dict(zip(cells, pool.map(play, cells.values(), chunksize=1)))
    for what, cell, rate, column, calls in cases:
        runs = played[repr(cell)]
        n, won = len(runs), int(runs[:, column].sum())
        met = min(at_least(won, n, rate), 1 - at_least(won + 1, n, rate)) >= 0.00135
        rows.append([f"{what}: finish rate", cell.steps, rate, won / n, met])
        if calls and rate * n >= 10:
            for name, (col, unit, each) in call.items():
                spent, expected = runs[:, col] / unit, calls * each / rate
                error = (spent - expected * runs[:, 0]).std() / math.sqrt(n) / rate
                got = spent.sum() / won
                rows.append([f"{what}: {name} per finished task", cell.steps, expected, float(got),
                             bool(abs(got - expected) <= 3 * error + 1e-9 * expected)])
    missed = [f"{r[0]} at {r[1]} steps" for r in rows if not r[4]]
    return {"cases": rows, "marks": [mark("B", "toy runs match the exact formulas within 3 standard errors",
                                          f"{len(rows) - len(missed)} of {len(rows)} comparisons"
                                          + "".join(f"; missed: {m}" for m in missed), not missed)]}

# ---- C: worlds whose winner is known ---------------------------------------------------------


@dataclass(frozen=True)
class Curve:
    """The true chance of finishing at each number of steps, never rising."""
    steps: tuple[int, ...]
    rates: tuple[float, ...]

    def crossing(self, q: float) -> tuple[float, str]:
        """By straight line between neighbours: no curve is fitted."""
        if self.rates[0] < q:
            return self.steps[0], "below"
        for i in range(1, len(self.steps)):
            if self.rates[i] < q:
                (a, b), (hi, lo) = self.steps[i - 1:i + 1], self.rates[i - 1:i + 1]
                return a + (b - a) * (hi - q) / (hi - lo), "on"
        return self.steps[-1], "above"

    def rungs(self) -> np.ndarray:
        return np.array([self.rates[self.steps.index(s)] for s in RUNGS])


def never_rising(rates: list[float]) -> tuple[float, ...]:
    """The closest non-increasing curve to rates that all rest on the same number of runs."""
    n = len(rates)
    return tuple(min(max(float(np.mean(rates[a:b + 1])) for b in range(i, n)) for a in range(i + 1)) for i in range(n))


def play_world(pool, world: dict, size: Size, todo: list[tuple[str, int]]) -> dict[tuple[str, int], np.ndarray]:
    """The runs of each (setup, number of steps)."""
    cells = [Cell(label, world["setups"][label], steps, world["domain"], world["budget_usd"], world["settings"],
                  world["profile"], world["prices"], size.truth_runs, world["seed"]) for label, steps in todo]
    return dict(zip(todo, pool.map(play, cells, chunksize=1)))


def measure(pool, world: dict, size: Size) -> tuple[dict[str, Curve], dict[tuple[str, int], np.ndarray]]:
    """The true curves: every rung first, then every whole number of steps between the rungs where one crosses."""
    table: dict[tuple[str, int], np.ndarray] = {}
    todo = [(label, s) for s in RUNGS for label in world["setups"]]
    while todo:
        table |= play_world(pool, world, size, todo)
        curves, more = {}, set()
        for label, args in world["setups"].items():
            steps = tuple(sorted(s for who, s in table if who == label))
            for column, name in enumerate((label, label + PICK)[:1 + (args["kind"] == "best_of")]):
                curves[name] = c = Curve(steps, never_rising([table[label, s][:, column].mean() for s in steps]))
                crossings = [at for at, state in map(c.crossing, (0.5, 0.8)) if state == "on"]
                more |= {(label, s) for at in crossings for a, b in zip(RUNGS, RUNGS[1:]) if a <= at <= b
                         for s in range(a, b)}
        todo = sorted(more - table.keys()) if size is not QUICK else []
    return curves, table


def rungs_between(a: float, b: float) -> float:
    return math.log(a / b) / math.log(RUNG)


def observe(rates: np.ndarray, each: int, extra: int, rng) -> Fit:
    """One small experiment: `each` runs on every rung, and `extra` more where next_rung wants them."""
    runs = np.full(len(RUNGS), each)
    wins = rng.binomial(runs, rates)
    batch = max(5, extra // 8)
    while extra > 0:
        i, more = score.next_rung(RUNGS, wins, runs), min(batch, extra)
        runs[i] += more
        wins[i] += rng.binomial(more, rates[i])
        extra -= more
    return Fit(RUNGS, wins, runs)


def try_out(curves: dict[str, np.ndarray], pairs: list[tuple[str, str]], level: float, each: int, extra: int,
            job: tuple[int, int]) -> tuple[list, list]:
    """Small experiments drawn from the true rates and scored: crossings per curve, and winners per pair."""
    seed, trials = job
    rng, crossings, winners = np.random.default_rng(seed), [], []
    for _ in range(trials):
        fits = {name: observe(rates, each, extra, rng) for name, rates in curves.items()}
        crossings.append({(name, q): f.crossing(q) for name, f in fits.items() for q in (0.5, 0.8)})
        winners.append([score.compare(fits[a], fits[b], 0.5, level).winner for a, b in pairs])
    return crossings, winners


def spread(pool, work: partial, seed: int, trials: int) -> list:
    """`work` on `trials` experiments in jobs of 5. The seeds do not depend on the number of processes."""
    jobs = [(seed * 10**6 + i, min(5, trials - i)) for i in range(0, trials, 5)]
    return saved(work.func.__name__, "score", (work.args, jobs), lambda: pool.map(work, jobs, chunksize=1))


def cost_spread(rows: np.ndarray, cap: int, n: int, column: str, job: tuple[int, int]) -> list[tuple | None]:
    """Intervals for the cost of finishing, each from `n` of the true runs."""
    rng = np.random.default_rng(job[0])
    found = [score.finish_cost(results(rows[rng.integers(len(rows), size=n)]), column, cap, rng) for _ in range(job[1])]
    return [f and (f["lo"], f["hi"]) for f in found]


def cost_winners(rows: np.ndarray, cap: int, n: int, ratio: float, level: float, job: tuple[int, int]) -> list:
    """The same runs under two labels, with everything `ratio` times cheaper under the first."""
    rng = np.random.default_rng(job[0])

    def some(cheaper):
        return results(rows[rng.integers(len(rows), size=n)], cheaper)
    found = [score.compare_cost(some(ratio), some(1), "dollars", cap, level, rng) for _ in range(job[1])]
    return [f and f.winner for f in found]


def judge_costs(pool, name: str, world: dict, table: dict, seed: int, size: Size) -> list[dict]:
    """How often the cost intervals hold the truth. Judged only where 99% of the small experiments have a finished
    run: those without one give no interval, and the few that are left would be the lucky ones."""
    out, n = [], world["cost_runs"]
    for (label, steps), rows in table.items():
        if steps not in world["cost_steps"]:
            continue
        rate = float(rows[:, 0].mean())
        row = {"world": name, "setup": label, "steps": steps, "rate": rate, "judged": (1 - rate)**n < 0.01}
        if not row["judged"]:
            out.append(row)
            continue
        for column, col, unit in (("dollars", 2, 1e12), ("wall_s", 3, 1)):
            truth = rows[:, col].sum() / rows[:, 0].sum() / unit
            got = [g for part in spread(pool, partial(cost_spread, rows, dollars(world["budget_usd"]), n, column),
                                        seed, size.trials) for g in part if g]
            out.append(row | {"column": column, "truth": truth, "trials": len(got),
                              "held": sum(lo <= truth <= hi for lo, hi in got)})
    return out


def judge(curves: dict[str, Curve], tried: tuple[list, list], design: str, pairs) -> tuple[list, list]:
    crossings = [c for part, _ in tried for c in part]
    winners = [w for _, part in tried for w in part]
    covers = []
    for (name, q) in crossings[0]:
        at, state = curves[name].crossing(q)
        got = [c[name, q] for c in crossings]
        row = {"curve": name, "design": design, "q": q, "truth": at, "state": state, "trials": len(got)}
        if state == "on":
            row |= {"held": sum(c.lo <= at <= c.hi for c in got),
                    "bias": float(np.mean([rungs_between(min(max(c.steps, 1), 120), at) for c in got])),
                    "width": float(np.median([rungs_between(max(c.hi, 1), max(c.lo, 1)) for c in got]))}
        else:
            row |= {"state_right": sum(c.state == state for c in got)}
        covers.append(row)
    named = []
    for i, (a, b) in enumerate(pairs):
        x, y = curves[a].crossing(0.5)[0], curves[b].crossing(0.5)[0]
        better = "a" if x > y else "b" if y > x else None
        count = Counter(w[i] for w in winners)
        named.append({"pair": [a, b], "design": design, "gap": rungs_between(x, y), "trials": len(winners),
                      "right": count[better] if better else 0,
                      "wrong": sum(count[w] for w in "ab" if w != better), "not_resolved": count[None]})
    return covers, named


EXPECT = {">": lambda gap: gap > 0.1, "not above": lambda gap: gap <= 0.1, "close to": lambda gap: abs(gap) < 0.5}


def expected(world: dict, curves: dict[str, Curve]) -> list[list]:
    """[in words, as expected?]. For the record: the truth is what was measured, never tuned to fit these."""
    out = []
    for a, relation, b in world["expect"]:
        gap = rungs_between(curves[a].crossing(0.5)[0], curves[b].crossing(0.5)[0])
        if relation == "> on short tasks":
            low = [curves[x].rungs()[:3].mean() for x in (a, b)]
            out.append([f"{a} finishes 3 to 6 steps more often than {b} ({low[0]:.2f} against {low[1]:.2f})",
                        bool(low[0] > low[1])])
        else:
            out.append([f"{a} {relation} {b} (gap {gap:+.2f} rungs)", EXPECT[relation](gap)])
    return out


def study_c(pool, size: Size) -> tuple[dict, dict]:
    file = json.loads(Path("configs/practice-worlds.json").read_text())
    out, covers, named, costs, measured = {}, [], [], [], {}
    worlds = dict(list(file["worlds"].items())[:size.worlds])
    exact = {f"{p}^steps": Curve(tuple(range(3, 41)), tuple(p**s for s in range(3, 41))) for p in (0.9, 0.95)}
    for number, (name, change) in enumerate([*worlds.items(), ("exact curves", None)]):
        if change is None:
            curves, table, pairs = exact, {}, [tuple(exact)]
        else:
            world = file["base"] | change
            world["profile"] = file["base"]["profile"] | change["profile"]
            world["setups"] = file["base"]["setups"] | change.get("setups", {})
            curves, table = measure(pool, world, size)
            measured[name] = table, world
            pairs = [("manager", "single"), ("manager", "best_of_3"), ("single", "best_of_3")]
            costs += judge_costs(pool, name, world, table, 100 + number, size)
        rates = {c: curve.rungs() for c, curve in curves.items()}
        for d, (design, (each, extra)) in enumerate(DESIGNS.items()):
            a, b = judge(curves, spread(pool, partial(try_out, rates, pairs, 0.975, each, extra),
                                        200 + 10 * number + d, size.trials), design, pairs)
            covers += [{"world": name} | row for row in a]
            named += [{"world": name} | row for row in b]
        out[name] = {"rates": {c: list(map(float, r)) for c, r in rates.items()},
                     "crossings": {c: {str(q): curve.crossing(q) for q in (0.5, 0.8)} for c, curve in curves.items()},
                     "fall_per_rung": {c: fall(curve) for c, curve in curves.items()},
                     "note": (change or {}).get("note", ""), "expected": expected(world, curves) if change else []}
        say(f"  world '{name}' done")
    return {"worlds": out, "coverage": covers, "winners": named, "costs": costs,
            "marks": marks_c(covers, named, costs, size)}, measured


def fall(curve: Curve) -> float | None:
    """Fall in log-odds per rung while the finish rate drops from 70% to 30%."""
    (hi, first), (lo, last) = curve.crossing(0.7), curve.crossing(0.3)
    return 2 * math.log(0.7 / 0.3) / rungs_between(lo, hi) if first == last == "on" else None


def marks_c(covers: list[dict], named: list[dict], costs: list[dict], size: Size) -> list[dict]:
    # The quick run measures the worlds at the rungs only, so there their true crossings are too rough to judge by.
    on = [c for c in covers if c["state"] == "on" and (size is not QUICK or c["world"] == "exact curves")]
    worst = min(on, key=lambda c: c["held"] / c["trials"])
    held, trials = sum(c["held"] for c in on), sum(c["trials"] for c in on)
    marks = [mark("C", "95% interval of the crossing holds the truth at least 90% of the time on every curve",
                  f"lowest {worst['held'] / worst['trials']:.1%} ({worst['world']}, {worst['curve']}, "
                  f"{worst['design']}, {worst['q']:.0%})",
                  all(no_more_than(0.10, c["trials"] - c["held"], c["trials"], size) for c in on)),
             mark("C", "... and at least 93% on average", f"{held / trials:.1%}",
                  no_more_than(0.07, trials - held, trials, size))]
    for design, limit in zip(DESIGNS, (0.2, 0.15, 0.15)):
        worst = max((c for c in on if c["q"] == 0.5 and c["design"] == design), key=lambda c: abs(c["bias"]))
        marks.append(mark("C", f"bias of the 50% crossing at most {limit} rung, {design}",
                          f"largest {worst['bias']:+.2f} ({worst['world']}, {worst['curve']})",
                          abs(worst["bias"]) <= limit + (QUICK_BIAS if size is QUICK else 0)))
    for words, limit, group in (("at least", 0.01, [w for w in named if abs(w["gap"]) >= 0.5]),
                                ("under", 0.03, [w for w in named if abs(w["gap"]) < 0.5])):
        if group:
            worst = max(group, key=lambda w: w["wrong"] / w["trials"])
            marks.append(mark("C", f"wrong winner at most {limit:.0%} where the true gap is {words} 0.5 rung",
                              f"highest {worst['wrong'] / worst['trials']:.1%} ({worst['world']}, "
                              f"{' against '.join(worst['pair'])}, {worst['design']})",
                              all(no_more_than(limit, w["wrong"], w["trials"], size) for w in group)))
    costs = [c for c in costs if c["judged"]]
    worst = min(costs, key=lambda c: c["held"] / c["trials"])
    marks.append(mark("C", "cost interval holds the truth at least 90% of the time",
                      f"lowest {worst['held'] / worst['trials']:.1%} ({worst['world']}, {worst['setup']}, "
                      f"{worst['steps']} steps, {worst['column']}, finish rate {worst['rate']:.2f})",
                      all(no_more_than(0.10, c["trials"] - c["held"], c["trials"], size) for c in costs)))
    return marks

# ---- D: no difference ------------------------------------------------------------------------


def agree(steps: int, a: np.ndarray, b: np.ndarray) -> list:
    """[steps, finish rate of a and b, mean dollars of a and b, all within 3 standard errors?]. Run number i of
    both is on the same task, so the error is that of the differences."""
    apart = a - b
    near = np.abs(apart.mean(0)) <= 3 * apart.std(0) / math.sqrt(len(apart))
    of = [float(x[:, col].mean()) / unit for col, unit in ((0, 1), (2, 1e12)) for x in (a, b)]
    return [steps, *of, bool(near[0] and near[2])]


def study_d(pool, size: Size, measured: dict) -> dict:
    """The single agent of the plain world runs again under a second label, so with other draws."""
    table, world = measured["plain"]
    copy = world | {"setups": {"single_copy": world["setups"]["single"]}}
    again = play_world(pool, copy, size, [("single_copy", s) for s in RUNGS])
    both = {s: np.concatenate([table["single", s], again["single_copy", s]]) for s in RUNGS}
    rungs = [agree(s, table["single", s], again["single_copy", s]) for s in RUNGS]
    differ = [str(r[0]) for r in rungs if not r[-1]]
    rates = np.array([both[s][:, 0].mean() for s in RUNGS])
    rows = []
    for d, (design, (each, extra)) in enumerate(DESIGNS.items()):
        tried = spread(pool, partial(try_out, {"a": rates, "b": rates}, [("a", "b")], 0.95, each, extra), 300 + d,
                       size.trials)
        won = [w[0] for _, part in tried for w in part]
        rows.append([f"crossing, {design}", sum(w is not None for w in won), len(won)])
    for steps in world["cost_steps"]:
        won = sum(spread(pool, partial(cost_winners, both[steps], dollars(world["budget_usd"]), world["cost_runs"], 1,
                                       0.95), 310 + steps, size.trials), [])
        rows.append([f"cost at {steps} steps, {world['cost_runs']} runs", sum(w is not None for w in won), len(won)])
    worst = max(rows, key=lambda r: r[1] / r[2])
    return {"rungs": rungs, "named": rows, "marks": [
        mark("D", "finish rate and mean spend of the two copies agree on every rung, within 3 standard errors",
             f"{len(RUNGS) - len(differ)} of {len(RUNGS)} rungs"
             + (f"; apart at {', '.join(differ)} steps" if differ else ""), not differ),
        mark("D", "a winner named between two copies at most 7% of the time",
             f"highest {worst[1] / worst[2]:.1%} ({worst[0]})",
             all(no_more_than(0.07, r[1], r[2], size) for r in rows))]}

# ---- E: how many runs ------------------------------------------------------------------------


def needed(repeats: tuple[int, ...], chances: list[float]) -> str:
    """Runs for a chance of 80%, read between the sizes tried."""
    for i, c in enumerate(chances):
        if c >= 0.8:
            if i == 0:
                return f"{repeats[0]} or fewer"
            share = (0.8 - chances[i - 1]) / (c - chances[i - 1])
            return f"about {repeats[i - 1] * (repeats[i] / repeats[i - 1])**share:.0f}"
    return f"over {repeats[-1]}"


def study_e(pool, size: Size, measured: dict) -> dict:
    gaps, costs = [], []
    for slope in size.slopes:
        curve = SLOPES[slope]
        for gap in size.gaps:
            rates = {"a": np.array([curve(s / RUNG**gap) for s in RUNGS]), "b": np.array([curve(s) for s in RUNGS])}
            for how in ("even", "placed"):
                chances = []
                for n in size.repeats:
                    each, extra = (n, 0) if how == "even" else (5, (n - 5) * len(RUNGS))
                    tried = spread(pool, partial(try_out, rates, [("a", "b")], 0.975, each, extra), 400 + n,
                                   size.trials)
                    chances.append(sum(w[0] == "a" for _, part in tried for w in part) / size.trials)
                gaps.append({"slope": slope, "gap": gap, "how": how, "chance": chances,
                             "needed": needed(size.repeats, chances)})
        say(f"  {slope} done")
    table, world = measured["plain"]
    pools = {s: rows for (label, s), rows in table.items() if label == "single"}
    for rate in (0.5, 0.8, 0.95):
        steps = min(pools, key=lambda s: (abs(pools[s][:, 0].mean() - rate), -s))
        for ratio in (1.25, 1.5, 2):
            chances = []
            for n in size.cost_repeats:
                won = sum(spread(pool, partial(cost_winners, pools[steps], dollars(world["budget_usd"]), n, ratio,
                                               1 - 0.05 / 3), 500 + n, size.trials), [])
                chances.append(sum(w == "a" for w in won) / size.trials)
            costs.append({"rate": float(pools[steps][:, 0].mean()), "ratio": ratio, "chance": chances,
                          "needed": needed(size.cost_repeats, chances)})
    return {"repeats": size.repeats, "gaps": gaps, "cost_repeats": size.cost_repeats, "costs": costs, "marks": []}

# ---- summary ---------------------------------------------------------------------------------


def rows_of(head: str, rows) -> list[str]:
    """`head`: the column names, split by |"""
    def cell(v):
        return "yes" if v is True else "NO" if v is False else f"{v:.3g}" if isinstance(v, float) else str(v)
    return [f"| {head} |", "|" + "---|" * (head.count("|") + 1),
            *("| " + " | ".join(map(cell, r)) + " |" for r in rows), ""]


def share(row: dict, key: str) -> str:
    return f"{row[key] / row['trials']:.1%}"


def show_a(a: dict) -> list[str]:
    text = ["## A. Real tasks, real checkers", "",
            "Runs that finished, by setup, kind of ladder, budget and steps.", ""]
    for name, e in a["experiments"].items():
        text += [f"### {name}", "", *rows_of("Setup | Ladder | Budget $ | Steps | Finished | Runs", e["finished"]),
                 *(f"- {w}" for w in (e["audit"] + e["wrong"])[:20]), ""]
    return text


def show_b(b: dict) -> list[str]:
    return ["## B. Against exact formulas", "", *rows_of("What | Steps | Expected | Got | Agrees", b["cases"])]


def show_c(c: dict) -> list[str]:
    text = ["## C. Worlds whose winner is known", "",
            "The truth is measured with many runs at every number of steps, not taken from what we expected.", ""]
    rungs = " | ".join(f"{s} steps" for s in RUNGS)
    for name, w in c["worlds"].items():
        curves = [[n, *(at if state == "on" else f"{state} the ladder" for at, state in x.values()),
                   w["fall_per_rung"][n] or "-", *w["rates"][n]] for n, x in w["crossings"].items()]
        text += [f"### {name}", "", *([w["note"], ""] if w["note"] else []),
                 *rows_of(f"Curve | True 50% crossing | True 80% crossing | Fall per rung | {rungs}", curves),
                 *(f"- {words}: {'as expected' if ok else 'NOT as expected'}" for words, ok in w["expected"]), ""]
    on = [[r["world"], r["curve"], r["design"], f"{r['q']:.0%}", r["truth"], share(r, "held"), f"{r['bias']:+.2f}",
           f"{r['width']:.1f}", "cautious" if r["held"] > 0.98 * r["trials"] else ""]
          for r in c["coverage"] if r["state"] == "on"]
    off = [[r["world"], r["curve"], r["design"], f"{r['q']:.0%}", r["state"], share(r, "state_right")]
           for r in c["coverage"] if r["state"] != "on"]
    named = [[r["world"], *r["pair"], r["design"], f"{r['gap']:+.2f}",
              *(share(r, k) for k in ("right", "wrong", "not_resolved"))] for r in c["winners"]]
    costs = [[r["world"], r["setup"], r["steps"], r["column"], r["rate"], r["truth"], r["trials"], share(r, "held")]
             for r in c["costs"] if r["judged"]]
    few = [[r["world"], r["setup"], r["steps"], r["rate"]] for r in c["costs"] if not r["judged"]]
    return text + [
        "### Crossings: how often the 95% interval holds the truth", "",
        "Over 98% means cautious: wider than needed, not wrong.", "",
        *rows_of("World | Curve | Design | Crossing | Truth | Holds it | Bias, rungs | Width, rungs | ", on),
        "### Crossings off the ladder: how often the report says so", "",
        *rows_of("World | Curve | Design | Crossing | Truth | Right", off),
        "### Winners named", "",
        *rows_of("World | First | Second | Design | True gap, rungs | Right | Wrong | Not resolved", named),
        "### Cost per finished task: how often the 95% interval holds the truth", "",
        *rows_of("World | Setup | Steps | Column | Finish rate | Truth | Experiments judged | Holds it", costs),
        "Too few finish to judge: more than 1 in 100 small experiments would hold no finished run, and so give no "
        "interval.", "", *rows_of("World | Setup | Steps | Finish rate", few)]


def show_d(d: dict) -> list[str]:
    return ["## D. Two copies of one setup", "",
            *rows_of("Steps | Finish rate, first | Second | Mean spend $, first | Second | Agree", d["rungs"]),
            *rows_of("Compared by | Winner named", [[r[0], f"{r[1] / r[2]:.1%}"] for r in d["named"]])]


def show_e(e: dict) -> list[str]:
    def rows(found, *keys):
        return [[*(r[k] for k in keys), *(f"{x:.0%}" for x in r["chance"]), r["needed"]] for r in found]
    sizes, cost_sizes = (" | ".join(f"{n} runs" for n in e[k]) for k in ("repeats", "cost_repeats"))
    return ["## E. How many runs", "",
            "Chance of telling two setups apart at the 50% crossing, by runs per rung for each setup. `placed`: 5 on "
            "every rung, the rest where the setup starts to fail; the same total. The last column is for a chance of "
            f"80%. A setup's runs are {len(RUNGS)} times these numbers, per ladder and budget.", "",
            *rows_of(f"Curve | Gap, rungs | Runs | {sizes} | Needed", rows(e["gaps"], "slope", "gap", "how")),
            "Chance of telling apart the cost per finished task, by runs of each setup on one rung.", "",
            *rows_of(f"Finish rate | Cost ratio | {cost_sizes} | Needed", rows(e["costs"], "rate", "ratio"))]


def write_summary(out: Path, studies: dict, quick: bool) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(studies, indent=1, default=lambda x: x.item()) + "\n")
    marks = [m for s in studies.values() for m in s["marks"]]
    show = {"A": show_a, "B": show_b, "C": show_c, "D": show_d, "E": show_e}
    text = ["# Practice run with simulated agents", "",
            "It tests the measuring, not the setups. **It cannot show which way of organising agents is better**: "
            "every agent here is simulated, with an ability we chose. A simulated manager's good plan is also exact "
            "and complete, which a real one's will not be. The money is invented too.", "",
            *(["Quick form: far too few draws to judge the scoring. A share counts as met if it is within 3 standard "
              "errors of its mark, and a bias if it is within its mark plus "
              f"{QUICK_BIAS} rung. Coverage and bias are judged on the exact curves only.", ""] if quick else []),
            f"## Marks: {sum(m['met'] for m in marks)} of {len(marks)} met", "",
            *rows_of("Study | Mark | Got | Met", [[m["study"], m["mark"], m["got"], m["met"]] for m in marks]),
            *(line for name in sorted(studies) for line in show[name](studies[name]))]
    (out / "summary.md").write_text("\n".join(text).rstrip() + "\n")


def main(quick: bool, studies: str = "ABCDE") -> int:
    """Exit code 0 if every mark is met."""
    size, done = QUICK if quick else FULL, {}

    def keep(name: str, result: dict) -> None:
        done[name] = result
        write_summary(size.out, done, quick)

    with Pool(size.processes) as pool:
        if "B" in studies:
            say("B. against exact formulas"); keep("B", study_b(pool, size))
        if "A" in studies:
            say("A. real tasks"); keep("A", study_a(size))
        if "C" in studies:
            say("C. known winners")
            c, measured = study_c(pool, size)
            keep("C", c)
            say("D. no difference"); keep("D", study_d(pool, size, measured))
            say("E. repeats"); keep("E", study_e(pool, size, measured))
    say(f"written to {size.out}")
    return int(not all(m["met"] for s in done.values() for m in s["marks"]))
