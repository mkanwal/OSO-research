"""Scoring: how hard a task each setup can finish, what finishing costs, and what is really resolved.

Reads only results.jsonl, experiment.json and the ladder files named there. A cell is one ladder at one
budget; cells are never pooled.
"""
import json
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from statistics import NormalDist
from typing import Literal

import numpy as np

from orchbench.money import dollars
from orchbench.types import Money, RunResult, Usage

FLOOR = 5                      # the client's minimum: with fewer runs on a rung, only raw counts are shown
DRAWS = 20_000
CURVES = 400_000
ROOT = 1.0969815577985598      # root**8 = root + 1: its powers spread points evenly
AT_LEAST = 200                 # curves that must share the weight: if fewer do, none is quite the true one
WIDER = 1.25                   # how much worse than the usual rule allows a curve may fit: none is quite the true one
CELLS = 20                     # per rung, where two setups are compared
COLUMNS = ("dollars", "wall_s", "fresh_in", "cache_write", "cache_read", "output")

# ---- hardest task ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Crossing:
    q: float
    steps: float               # posterior median, kept in the interval, not cut to the ladder; 0 = never that often
    lo: float                  # 95% interval
    hi: float
    state: Literal["on", "below", "above"]


@dataclass(frozen=True)
class Contrast:
    ratio: float               # a / b
    lo: float
    hi: float
    winner: Literal["a", "b"] | None                       # None = not resolved


def _normal(z):
    """The normal curve in Page's short form, off by at most 0.0002."""
    return 1 / (1 + np.exp(-np.clip(z * (1.6 + 0.07 * z**2), -50, 50)))


@lru_cache(maxsize=16)
def _curves(steps: tuple[int, ...]):
    """The rungs' positions x (one unit apart on average) and every curve considered, all as likely before any run.

    A curve is an early loss that levels off (mistakes nobody notices) times a cliff (the money runs out):
    [1 - lost (1 - exp(-(rate steps)^bend))] cliff(s (d - x)). With lost = 1 and bend = 1 the first part is p^steps."""
    if not steps or steps[0] < 1 or any(a >= b for a, b in zip(steps, steps[1:])):
        raise ValueError(f"steps must rise: {steps}")
    log = np.log2(steps)
    unit = (log[-1] - log[0]) / (len(steps) - 1) if len(steps) > 1 else 1.0
    x = (log - log[0]) / unit
    u = (0.5 + np.outer(ROOT ** -np.arange(1, 8), np.arange(1, CURVES + 1))) % 1       # fills the 7 dimensions evenly
    z = np.linspace(-5, 5, 4001)
    d = -3 + (x[-1] + 4.5) * u[0]
    s = 1.5 * np.exp(0.8 * np.interp(u[1], _normal(z), z))           # a fixed budget can end a curve steeply
    lost = np.select([u[2] < 0.15, u[2] < 0.3], [0, 1], u[3])
    rate = 0.02 * 150 ** u[4]
    bend = np.where(u[5] < 0.3, 1, 0.5 * 32 ** ((u[5] - 0.3) / 0.7))           # 0.5 to 16: a share can go all at once

    def finish(x):
        """P(finish) of every curve, at one x or one for each."""
        left = 1 - lost * -np.expm1(-(rate * 2 ** (log[0] + unit * x)) ** bend)
        z = s * (d - x)
        cliff = np.select([u[6] < 0.4, u[6] < 0.6], [_normal(z), 1 / (1 + np.exp(np.clip(-1.7 * z, -50, 50)))],
                          np.exp(-np.log(2) * np.exp(np.minimum(-1.18 * z, 6))))            # falls faster at its foot
        return left * cliff
    p = np.clip([finish(at) for at in x], 1e-12, 1 - 1e-12)
    fast = (a.astype(np.float32) for a in (p, np.log(p), np.log1p(-p)))      # studies fit many thousands
    return log[0], unit, len(steps) - 1, finish, *fast


@lru_cache(maxsize=32)
def _crossings(steps: tuple[int, ...], q: float):
    """Where each curve crosses q, in units of x, by halving; and the order that sorts them."""
    _, _, top, finish, *_ = _curves(steps)
    lo, hi = np.full(CURVES, -3.0), np.full(CURVES, top + 5.0)
    at_all = finish(lo) > q
    for _ in range(16):
        mid = (lo + hi) / 2
        over = finish(mid) > q
        lo, hi = np.where(over, mid, lo), np.where(over, hi, mid)
    at = np.where(at_all, hi, -np.inf)                     # -inf: never finishes that often
    return at, np.argsort(at)


def _quantile(values, order, weight, q):
    total = np.cumsum(weight[order], dtype=float)
    return values[order[np.minimum(np.searchsorted(total, np.asarray(q) * total[-1]), len(order) - 1)]]


def _allowed(level: float) -> float:
    """How far below the best curve's log-likelihood a curve may lie and still count, for an interval of this level."""
    return WIDER * NormalDist().inv_cdf((1 + level) / 2) ** 2 / 2


class Fit:
    """Chance of finishing against steps: an early loss, then a cliff, weighed by the results.

    An interval holds every crossing that some curve explains nearly as well as the best curve does. How likely a
    curve was thought beforehand plays no part in it: with few runs that would hide what the runs cannot rule out."""

    def __init__(self, steps: Sequence[int], wins: Sequence[int], runs: Sequence[int]):
        self.steps = tuple(int(n) for n in steps)
        wins, runs = np.asarray(wins, np.float32), np.asarray(runs, np.float32)
        if not len(self.steps) == len(wins) == len(runs) or (wins < 0).any() or (wins > runs).any():
            raise ValueError("one count of wins, within its runs, is needed per rung")
        *_, self._p, log_p, log_not_p = _curves(self.steps)
        w = wins @ log_p + (runs - wins) @ log_not_p
        share = np.clip(wins / np.maximum(runs, 1), 1e-12, 1 - 1e-12, dtype=float)
        misfit = 2 * (wins @ np.log(share) + (runs - wins) @ np.log1p(-share) - w.max())
        by_chance = max(1, len(runs) - 4)                  # a curve's height, two places and steepness take up 4 rungs
        w = (w - w.max()) * by_chance / max(misfit, by_chance)       # rungs off any smooth curve: trusted less
        while (v := np.exp(w)).sum() ** 2 < AT_LEAST * (v @ v):
            w *= 0.8                                       # trust the runs less, until enough curves share the weight
        self._weight, self._log = v / v.sum(), w

    def _to_steps(self, x):
        low, unit, *_ = _curves(self.steps)
        return 2.0 ** (low + unit * x)

    def crossing(self, q: float) -> Crossing:
        at, order = _crossings(self.steps, q)
        near = at[self._log >= -_allowed(0.95)]
        lo, hi = near.min(), near.max()
        mid = np.clip(_quantile(at, order, self._weight, 0.5), lo, hi)
        top = _curves(self.steps)[2]
        state = "below" if mid < -1e-9 else "above" if mid > top + 1e-9 else "on"
        return Crossing(q, *(float(self._to_steps(x)) for x in (mid, lo, hi)), state)

    def curve(self) -> np.ndarray:
        """Mean P(finish) per rung."""
        return self._p @ self._weight

    def slope(self) -> float:
        """Fall in log-odds per rung at the 50% crossing, posterior median."""
        finish, at = _curves(self.steps)[3], np.maximum(_crossings(self.steps, 0.5)[0], -3)
        p = np.clip([finish(at - 0.05), finish(at + 0.05)], 1e-12, 1 - 1e-12)
        fall = -np.diff(np.log(p / (1 - p)), axis=0)[0] / 0.1
        return float(_quantile(fall, np.argsort(fall), self._weight, 0.5))


def compare(a: Fit, b: Fit, q: float, level: float) -> Contrast:
    """Ratio of the steps at which a and b finish a share q, both cut to the ladder. More wins. The interval holds
    every ratio that some pair of curves explains nearly as well as the best pair does."""
    if a.steps != b.steps:
        raise ValueError("two ladders are never compared")
    _, unit, top, *_ = _curves(a.steps)
    at, best = _crossings(a.steps, q)[0], np.full((2, top * CELLS + 1), -np.inf)     # of the curves that cross there
    for row, f in zip(best, (a, b)):
        near = f._log >= -_allowed(level)
        np.maximum.at(row, np.rint(np.clip(at[near], 0, top) * CELLS).astype(int), f._log[near])
    i, j = np.nonzero(best[0][:, None] + best[1] >= -_allowed(level))
    lo, hi = (2.0 ** (unit * (i - j)[k] / CELLS) for k in ((i - j).argmin(), (i - j).argmax()))
    x, y = (np.clip(f.crossing(q).steps, f.steps[0], f.steps[-1]) for f in (a, b))
    return Contrast(float(np.clip(x / y, lo, hi)), float(lo), float(hi), "a" if lo > 1 else "b" if hi < 1 else None)


def next_rung(steps: Sequence[int], wins: Sequence[int], runs: Sequence[int]) -> int:
    """The rung to add runs to: the fewest runs among those that neither always pass nor always fail."""
    p = Fit(steps, wins, runs).curve()
    open_ = [i for i in range(len(p)) if 0.1 <= p[i] <= 0.9]
    return min(open_ or range(len(p)), key=lambda i: (runs[i] if open_ else 0, abs(p[i] - 0.5)))


def verdict(single: Contrast, tries: Contrast) -> str:
    """The client's bar: a team helps only if it beats both. The team is "a" in both contrasts."""
    names = {"the single agent": single, "the separate tries": tries}
    beaten = [n for n, c in names.items() if c.winner == "a"]
    if len(beaten) == 2:
        return "beats both the single agent and the separate tries"
    rest = [f"against {n}: " + ("not resolved" if c.winner is None else "the team is worse")
            for n, c in names.items() if c.winner != "a"]
    return "; ".join([f"beats only {beaten[0]}" if beaten else "beats neither", *rest])


def falls_with_steps(wins, runs, rng) -> tuple[Literal["falls", "does not fall", "cannot tell"], str]:
    """Does the single agent get worse as steps rise? If not, the tasks are at fault."""
    wins, runs = np.asarray(wins, float), np.asarray(runs, float)
    wins, runs = wins[runs > 0], runs[runs > 0]
    n = len(runs)
    if n < 2:
        return "cannot tell", "fewer than two rungs have runs"
    p = rng.beta(0.5 + wins, 0.5 + runs - wins, (DRAWS, n))
    drop = p[:, :n // 2].mean(1) - p[:, (n + 1) // 2:].mean(1)       # the middle rung of an odd ladder is left out
    rate = (wins / runs).mean()                            # per rung, so extra runs on one rung don't tilt it
    rises = (p[:, 1:] > p[:, :-1]).mean(0)
    if rises.max() > 1 - 0.01 / (n - 1):
        return "does not fall", "do not trust: more steps is not harder here (a longer rung is finished more often)"
    if 0.1 <= rate <= 0.9 and (drop < 0.2).mean() >= 0.95:
        return "does not fall", "do not trust: more steps is not harder here (the finish rate hardly drops)"
    if (drop > 0).mean() >= 0.95:
        return "falls", "the single agent finishes less often as steps rise"
    if not 0.1 <= rate <= 0.9:
        return "cannot tell", "the budget or ladder range does not test this: nearly all runs " + \
            ("pass" if rate > 0.9 else "fail")
    return "cannot tell", "too few runs"

# ---- cost of finishing -----------------------------------------------------------------------


def _spend(runs: list[RunResult], column: str) -> np.ndarray:
    if column == "dollars":
        return np.array([r.spent / 1e12 for r in runs])
    return np.array([float(r.wall_s if column == "wall_s" else getattr(r.usage, column)) for r in runs])


def _cost_draws(runs: list[RunResult], column: str, cap: Money, rng) -> np.ndarray:
    """Draws of the cost per finished task: mean finished + (1-P)/P * mean failed."""
    spend = _spend(runs, column)
    won = np.array([r.status == "finished" for r in runs])
    if won.all():              # nothing seen of a failure: take it to use the whole cap
        paid = _spend(runs, "dollars").mean()
        lost = np.array([cap / 1e12 if column == "dollars" else spend.mean() * (cap / 1e12 / paid if paid else 1)])
    else:
        lost = spend[~won]
    p = rng.beta(0.5 + won.sum(), 0.5 + (~won).sum(), DRAWS)

    def mean(costs):           # Bayesian bootstrap
        return rng.dirichlet(np.ones(len(costs)), DRAWS) @ costs
    return mean(spend[won]) + (1 - p) / p * mean(lost)


def finish_cost(runs: list[RunResult], column: str, cap: Money, rng) -> dict | None:
    """Spending of all runs per finished task, with a 95% interval. None: no finished run."""
    finished = sum(r.status == "finished" for r in runs)
    if not finished:
        return None
    spend = _spend(runs, column)
    cost = float(spend.sum() / finished)
    lo, hi = np.quantile(_cost_draws(runs, column, cap, rng), [0.025, 0.975])
    return {"cost": cost, "lo": min(cost, float(lo)), "hi": max(cost, float(hi)),
            "median": float(np.median(spend)), "p90": float(np.quantile(spend, 0.9))}


def compare_cost(a: list[RunResult], b: list[RunResult], column: str, cap: Money, level: float,
                 rng) -> Contrast | None:
    """Ratio of cost per finished task; less wins. None if either has no finished run, or used none of this."""
    if not all(any(r.status == "finished" for r in runs) and _spend(runs, column).any() for runs in (a, b)):
        return None
    ratios = _cost_draws(a, column, cap, rng) / _cost_draws(b, column, cap, rng)
    lo, mid, hi = np.quantile(ratios, [(1 - level) / 2, 0.5, (1 + level) / 2])
    return Contrast(float(mid), float(lo), float(hi), "a" if hi < 1 else "b" if lo > 1 else None)

# ---- a whole experiment ----------------------------------------------------------------------


def _load_results(path: Path) -> list[RunResult]:
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    twice = [i for i, n in Counter(row["run_id"] for row in rows).items() if n > 1]
    if twice:
        raise ValueError(f"{path}: runs listed twice: {twice[:5]}")
    return [RunResult(**{**row, "usage": Usage(**row["usage"])}) for row in rows]


def _settings(args: dict):
    """Every setting of a setup, those of the setups inside it included."""
    for key, value in args.items():
        yield key, value
        if isinstance(value, dict):
            yield from _settings(value)


def _fit(steps, wins, runs) -> tuple[Fit | None, dict | None]:
    """The fit and what the report shows of it; nothing if a rung has fewer runs than the client's minimum."""
    if min(runs) < FLOOR:
        return None, None
    fit = Fit(steps, wins, runs)
    return fit, {"half": asdict(fit.crossing(0.5)), "most": asdict(fit.crossing(0.8)), "slope": fit.slope(),
                 "curve": [float(p) for p in fit.curve()]}


def _score_setup(args: dict, steps: list[int], runs: list[RunResult], planned: int) -> tuple[Fit | None, dict]:
    """One setup in one cell."""
    valid = [r for r in runs if r.status != "void"]
    per_rung = [[r for r in valid if r.steps == n] for n in steps]
    counts = [len(rung) for rung in per_rung]
    wins = [sum(r.status == "finished" for r in rung) for rung in per_rung]
    fit, shown = _fit(steps, wins, counts)
    out = {"wins": wins, "runs": counts, "fit": shown, "voids": len(runs) - len(valid), "notes": [],
           "refused_usd": float(np.mean([r.unspent_refused for r in valid])) / 1e12 if valid else 0.0}
    settings = list(_settings(args))
    if len({v for k, v in settings if k.endswith("model")}) > 1:
        out["notes"].append("organisation and model choice together")
    done = len({re.sub(r"\.r\d+$", "", r.run_id) for r in runs})
    if done < planned:
        out["notes"].append(f"unfinished: {done} of {planned} runs done")
    if args["kind"] == "best_of":
        if ("stop_at_first", True) in settings:
            out["notes"].append("ceiling not measured: tries stopped early")
        else:
            best = [sum(r.ceiling for r in rung) for rung in per_rung]
            out["ceiling"] = {"wins": best, "fit": _fit(steps, best, counts)[1]}
    return fit, out


def _score_teams(cell: dict, fits: dict[str, Fit | None], kinds: dict[str, str], baselines: list[str],
                 n_cells: int) -> None:
    """Each team against each baseline, and the verdict. Adds "contrasts" and "verdicts" to the cell."""
    teams = [s for s in fits if s not in baselines]
    level = 1 - 0.05 / max(1, len(teams) * len(baselines))
    strict = 1 - 0.05 / max(1, len(teams) * len(baselines) * n_cells)
    for team in teams:
        found = {}
        for base in baselines:
            if fits[team] and fits[base]:
                c = found[base] = compare(fits[team], fits[base], 0.5, level)
                firm = c.winner is not None and compare(fits[team], fits[base], 0.5, strict).winner == c.winner
                cell["contrasts"].append({"team": team, "baseline": base, "half": asdict(c), "firm": firm,
                                          "most": asdict(compare(fits[team], fits[base], 0.8, level))})
        by_kind = {kinds[b]: b for b in baselines}
        if len(baselines) != 2 or set(by_kind) != {"single", "best_of"}:
            text, firm = "no verdict: it needs one single agent and one set of separate tries as baselines", False
        elif len(found) < 2:
            text, firm = f"no verdict: a rung has fewer than {FLOOR} runs", False
        else:
            text = verdict(found[by_kind["single"]], found[by_kind["best_of"]])
            won = [c["firm"] for c in cell["contrasts"] if c["team"] == team and c["half"]["winner"] == "a"]
            firm = bool(won) and all(won)
        cell["verdicts"][team] = {"text": text, "firm": firm}


def _score_costs(steps: int, runs: dict[str, list[RunResult]], cap: Money, ranking: bool, rng) -> list[dict]:
    """Cost of finishing on one rung: one entry per column in which anything was used."""
    enough = {s: rs for s, rs in runs.items() if len(rs) >= FLOOR}
    out = []
    for column in COLUMNS:
        if not any(_spend(rs, column).any() for rs in enough.values()):
            continue
        entry = {"steps": steps, "column": column, "contrasts": [],
                 "setups": {s: finish_cost(rs, column, cap, rng) for s, rs in enough.items()}}
        able = [s for s, cost in entry["setups"].items() if cost]
        level = 1 - 0.05 / max(1, len(able) * (len(able) - 1) // 2)
        for a, b in combinations(able, 2) if ranking else ():
            c = compare_cost(enough[a], enough[b], column, cap, level, rng)
            if c:
                entry["contrasts"].append({"a": a, "b": b, **asdict(c)})
        out.append(entry)
    return out


def score_experiment(folder: Path) -> dict:
    """Audits, scores every cell and writes scores.json. Refuses a folder whose audit finds a problem."""
    from orchbench.audit import audit_experiment           # package 1; not needed to use the statistics above
    from orchbench.config import differences, load_experiment, load_ladder
    folder = Path(folder)
    problems = audit_experiment(folder)
    if problems:
        raise ValueError(f"the audit found {len(problems)} problems, first: {problems[0]}")
    differs = differences(load_experiment(folder / "experiment.json"))
    exp = json.loads((folder / "experiment.json").read_text())
    results = _load_results(folder / "results.jsonl")
    rng = np.random.default_rng(exp["seed"])
    ranking = exp["purpose"] == "ranking"
    kinds = {s: args["kind"] for s, args in exp["setups"].items()}
    ladders = {(x.domain, x.kind): [k.nodes for k in x.rungs] for x in map(load_ladder, exp["ladders"])}
    for r in results:
        if (r.setup not in exp["setups"] or r.budget_usd not in exp["budgets_usd"]
                or r.steps not in ladders.get((r.domain, r.kind), ())):
            raise ValueError(f"{r.run_id} is not a run of this experiment")
    cells = [(*ladder, budget) for ladder in ladders for budget in exp["budgets_usd"]]      # planned, run or not
    scores = {"name": exp["name"], "purpose": exp["purpose"], "prices": exp["prices"],
              "main_budget_usd": exp["main_budget_usd"], "differences": differs, "unfinished": [], "cells": []}
    for domain, kind, budget in cells:
        steps = ladders[domain, kind]
        here = {s: [r for r in results if (r.domain, r.kind, r.budget_usd, r.setup) == (domain, kind, budget, s)]
                for s in exp["setups"]}
        planned = exp["extra_runs"] + sum(max(exp["min_runs"], exp["cost_runs"] if n in exp["cost_steps"] else 0)
                                          for n in steps)
        cell = {"ladder": f"{domain} {kind}", "budget_usd": budget, "reveal": exp["settings"]["reveal"],
                "steps": steps, "setups": {}, "contrasts": [], "verdicts": {}, "costs": []}
        fits = {}
        for s, args in exp["setups"].items():
            fits[s], cell["setups"][s] = _score_setup(args, steps, here[s], planned)
            scores["unfinished"] += [f"{cell['ladder']}, ${budget}, {s}: {note}"
                                     for note in cell["setups"][s]["notes"] if note.startswith("unfinished")]
        single = next((s for s in exp["baselines"] if kinds[s] == "single"), None)
        if single is None or fits[single] is None:
            sound = "cannot tell", "too few runs" if single else "no single agent among the baselines"
        else:
            sound = falls_with_steps(cell["setups"][single]["wins"], cell["setups"][single]["runs"], rng)
        cell["tasks"] = {"state": sound[0], "why": sound[1]}
        if ranking:
            _score_teams(cell, fits, kinds, exp["baselines"], len(cells))
        for n in exp["cost_steps"]:
            valid = {s: [r for r in rs if r.steps == n and r.status != "void"] for s, rs in here.items()}
            cell["costs"] += _score_costs(n, valid, dollars(budget), ranking, rng)
        scores["cells"].append(cell)
    scores["cells_tested"] = sum(bool(c["contrasts"]) for c in scores["cells"])
    scores["cost_tables_tested"] = sum(bool(e["contrasts"]) for c in scores["cells"] for e in c["costs"])
    voids = Counter((r.setup, f"{r.domain} {r.kind}", r.budget_usd, r.steps, r.stop)
                    for r in results if r.status == "void")
    scores["voids"] = [dict(zip(("setup", "ladder", "budget_usd", "steps", "cause", "count"), (*key, n)))
                       for key, n in sorted(voids.items())]
    # A log set aside is that of a run which was stopped before its end; it was done again under the same id.
    scores["cut_off"] = dict(sorted(Counter(f.name.split("__")[0] for f in (folder / "stopped").glob("*.jsonl")).items()))
    (folder / "scores.json").write_text(json.dumps(scores, indent=1))
    return scores
