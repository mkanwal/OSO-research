"""The experiment file, read strictly: a missing, unknown or mistyped key is refused before anything runs."""
import hashlib
import json
import re
import types
from dataclasses import dataclass, fields, is_dataclass
from pathlib import Path
from typing import Any, Literal, Union, get_args, get_origin, get_type_hints

from orchbench.money import PriceSheet, dollars
from orchbench.types import Knobs, Settings

DECIDED = Path(__file__).resolve().parent.parent / "configs" / "decided.json"
CLIENTS = {"script": {"miss": float, "tokens": int, "seconds": float}, "sim": {"profiles": str}}      # kind -> keys
LABEL = re.compile(r"[A-Za-z0-9][\w.-]*")         # what may stand in a file name


@dataclass(frozen=True)
class Experiment:
    name: str
    purpose: Literal["ranking", "diagnosis"]
    seed: int
    prices: str
    ladders: list[str]
    budgets_usd: list[str]
    main_budget_usd: str
    min_runs: int
    extra_runs: int                               # per setup, ladder and budget
    batch: int
    cost_steps: list[int]
    cost_runs: int                                # the least number of runs on each rung in cost_steps
    baselines: list[str]
    settings: Settings
    client: dict[str, Any]
    setups: dict[str, dict]


@dataclass(frozen=True)
class Ladder:
    domain: str
    kind: str
    seed: int
    rungs: list[Knobs]


def strict(kind: Any, value: Any, where: str) -> Any:
    """`value` as `kind`. JSON objects become dataclasses with exactly the same keys."""
    if is_dataclass(kind):
        hints = get_type_hints(kind)
        names = {f.name for f in fields(kind)}
        if not isinstance(value, dict) or set(value) != names:
            keys = set(value) if isinstance(value, dict) else set()
            raise ValueError(f"{where}: missing {sorted(names - keys)}, unknown {sorted(keys - names)}")
        return kind(**{n: strict(hints[n], v, f"{where}.{n}") for n, v in value.items()})
    origin, args = get_origin(kind), get_args(kind)
    if origin is Literal:
        ok = value in args
    elif origin in (Union, types.UnionType):
        ok = any(value is None if a is type(None) else type(value) is a for a in args)
    elif origin is list:
        ok = isinstance(value, list)
        value = [strict(args[0], v, f"{where}[{i}]") for i, v in enumerate(value)] if ok else value
    elif kind is float:
        ok = type(value) in (int, float)
    else:
        ok = kind is Any or type(value) is (origin or kind)
    if not ok:
        raise ValueError(f"{where}: {value!r} is not {kind}")
    return value


def need(ok: bool, what: str) -> None:
    if not ok:
        raise ValueError(what)


def load_ladder(path: str | Path) -> Ladder:
    ladder = strict(Ladder, json.loads(Path(path).read_text()), str(path))
    steps = [k.nodes for k in ladder.rungs]
    need(bool(steps) and steps == sorted(set(steps)), f"{path}: rungs must rise in steps")
    need(len({(k.fan_in, k.coupling, k.hardness) for k in ladder.rungs}) == 1,
         f"{path}: fan_in, coupling and hardness must be the same on every rung")
    return ladder


def load_experiment(path: str | Path) -> Experiment:
    from orchbench.setups import make_setup                    # setups.py uses `strict`
    exp = strict(Experiment, json.loads(Path(path).read_text()), str(path))
    need(all(LABEL.fullmatch(n) and "__" not in n for n in (exp.name, *exp.setups)), "names must fit in a file name")
    need(bool(exp.setups and exp.ladders and exp.budgets_usd), "at least one setup, ladder and budget is needed")
    need(all(len(set(x)) == len(x) for x in (exp.ladders, list(map(dollars, exp.budgets_usd)), exp.cost_steps)),
         "something is listed twice")
    need(all(dollars(b) > 0 for b in exp.budgets_usd), "a budget must be above 0")
    need(exp.main_budget_usd in exp.budgets_usd, "main_budget_usd is not one of budgets_usd")
    need(set(exp.baselines) <= set(exp.setups), "a baseline is not among the setups")
    need(exp.min_runs >= 1 and exp.batch >= 1 and exp.extra_runs >= 0 and exp.cost_runs >= 0, "bad number of runs")
    s = exp.settings
    need(s.max_parallel >= 1 and 1 <= s.min_output <= s.max_output and s.wall_limit_s > 0 and s.check_seconds >= 0,
         "bad settings")
    dollars(s.check_usd_per_second)
    kind, args = exp.client.get("kind"), {k: v for k, v in exp.client.items() if k != "kind"}
    need(kind in CLIENTS, f"no client of kind {kind!r}")
    need(args.keys() == CLIENTS[kind].keys(), f"client {kind}: its keys must be {sorted(CLIENTS[kind])}")
    for k, v in args.items():
        strict(CLIENTS[kind][k], v, f"client.{k}")
    ladders = [load_ladder(p) for p in exp.ladders]
    need(len({(ladder.domain, ladder.kind) for ladder in ladders}) == len(ladders),
         "two ladders with one domain and kind")
    rungs = {k.nodes for ladder in ladders for k in ladder.rungs}
    need(set(exp.cost_steps) <= rungs, "cost_steps names a rung that no ladder has")
    priced = PriceSheet(exp.prices).models
    for label, args in exp.setups.items():
        make_setup(args)
        for model in models(args):
            need(model in priced, f"setup {label}: no price for the model {model}")
    return exp


def models(args: dict) -> list[str]:
    """Every model a setup uses, those of an inner setup included."""
    return [m for k, v in args.items()
            for m in (models(v) if isinstance(v, dict) else [v] if k.endswith("model") else [])]


def differences(exp: Experiment) -> list[str]:
    """Every setting that differs from what the client decided."""
    decided = json.loads(DECIDED.read_text())
    ours = {"reveal": exp.settings.reveal, "max_parallel": exp.settings.max_parallel,
            "min_runs": min(exp.min_runs, decided["min_runs"]),      # five is a minimum
            "kinds": sorted({load_ladder(p).kind for p in exp.ladders}),
            "baselines": sorted({exp.setups[b]["kind"] for b in exp.baselines})}
    return [f"{k} is {ours[k]}, decided {v}" for k, v in decided.items()
            if ours[k] != (sorted(v) if isinstance(v, list) else v)]


def files_sha(path: str | Path) -> str:
    """Of an experiment file and every file it names: prices, ladders and the agents' profiles."""
    exp = json.loads(Path(path).read_text())
    files = [path, exp["prices"], *exp["ladders"], *filter(None, [exp["client"].get("profiles")])]
    return hashlib.sha256("".join(hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files).encode()).hexdigest()


def seed_for(seed: int, run_id: str) -> int:
    return int.from_bytes(hashlib.sha256(f"{seed}/{run_id}".encode()).digest()[:8], "big")
