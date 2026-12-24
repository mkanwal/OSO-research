"""Helpers for the harness tests: toy tasks, scripted clients and logs."""
import json
from pathlib import Path

from orchbench.money import PriceSheet
from orchbench.prompts import put
from orchbench.run import run_one
from orchbench.toy import Script, ToyDomain
from orchbench.types import Knobs, Reply, RunSpec, Settings, Usage

HERE = Path(__file__).resolve().parent.parent
SHEET = HERE / "prices" / "sim-2026-12-24.json"
PRICES = PriceSheet(SHEET)
SINGLE = {"kind": "single", "model": "sim-strong", "fresh_after": 4}
MANAGER = {"kind": "manager", "manager_model": "sim-strong", "worker_model": "sim-cheap", "tries": 4,
           "fresh_after": None}
BEST = {"kind": "best_of", "k": 3, "inner": SINGLE, "pick_model": "sim-strong", "pick_reserve": "0.05",
        "stop_at_first": False}
KINDS = {"single": SINGLE, "manager": MANAGER, "best_of": BEST}


def settings(**changes) -> Settings:
    return Settings(**{**dict(reveal="hidden", max_parallel=4, min_output=200, max_output=1000, wall_limit_s=86400.0,
                              check_seconds=1.0, check_usd_per_second="0"), **changes})


def task(steps=4, tight=False, domain="toy", seed=5):
    knobs = Knobs(steps, steps, 1, 1, 1, 2) if tight else Knobs(steps, 2 if steps < 5 else 3 if steps < 14 else 4, steps, 3, 0, 2)
    return ToyDomain(domain).make(knobs, "tight" if tight else "loose", seed, 0)


class Client:
    """Answers with say(request, n), n counting that agent's calls from 0: a text, or a whole Reply."""

    def __init__(self, say, bound=lambda r: 1000, seconds=1.0):
        self.say, self.max_input_tokens, self.seconds = say, bound, seconds
        self.requests = []

    async def complete(self, r):
        n = sum(q.agent == r.agent for q in self.requests)
        self.requests.append(r)
        said = self.say(r, n)
        return said if isinstance(said, Reply) else Reply(said, Usage(100, 0, 0, 100), self.seconds)


def run(setup, t, client=None, budget="2.00", folder=None, domain=None, seed=1, virtual=True, **changes):
    """-> (result, log events)"""
    spec = RunSpec("run", "label", setup, t.id, budget, settings(**changes), seed)
    result = run_one(spec, t, domain or ToyDomain(t.domain), client or Script(t, 0.2, seed), PRICES,
                     folder and folder / "logs", virtual)
    return result, events(folder / "logs" / "run.jsonl") if folder else []


def events(log: Path) -> list[dict]:
    return [json.loads(line) for line in log.read_text().splitlines()]


def of(log: list[dict], kind: str) -> list[dict]:
    return [e for e in log if e["e"] == kind]


def right(t, *names) -> str:
    return "\n".join(put("piece", n, t.reference[n]) for n in names)


def wrong(t, name, kind="wrong") -> str:
    return put("piece", name, next(b.text for b in t.broken if (b.node, b.kind) == (name, kind)))


def assign(t, *names) -> str:
    nodes = {n.name: n for n in t.nodes}
    return "\n".join(put("assign", n, nodes[n].statement, nodes[n].deps) for n in names)
