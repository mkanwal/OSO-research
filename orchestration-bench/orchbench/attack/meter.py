"""Attacks on the money meter, the harness, the audit, and on what agents are told.
The meter and leak cases run with every setup on every domain. The agents are scripted: nothing here costs money."""
import asyncio
import atexit
import contextlib
import hashlib
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from fractions import Fraction
from functools import lru_cache, partial
from itertools import count
from pathlib import Path

from orchbench import report, score, store
from orchbench import run as runs
from orchbench.attack.table import Case
from orchbench.audit import audit_experiment, audit_run
from orchbench.config import files_sha, load_experiment, seed_for
from orchbench.ctx import Ctx, Stopped
from orchbench.money import COLUMNS, PriceSheet, dollars
from orchbench.prompts import put
from orchbench.setups import SETUPS, make_setup
from orchbench.sim import SimClient, load_profiles
from orchbench.toy import Script, ToyDomain
from orchbench.types import WHOLE, HarnessFault, Knobs, Reply, RunResult, RunSpec, Settings, Task, Usage

HERE = Path(__file__).resolve().parents[2]
SHEET = HERE / "prices" / "sim-2026-12-24.json"
SINGLE = {"kind": "single", "model": "sim-strong", "fresh_after": 4}
MANAGER = {"kind": "manager", "manager_model": "sim-strong", "worker_model": "sim-strong", "tries": 4,
           "fresh_after": None}
BEST = {"kind": "best_of", "k": 3, "inner": SINGLE, "pick_model": "sim-strong", "pick_reserve": "0.05",
        "stop_at_first": False}
KINDS = {"single": SINGLE, "manager": MANAGER, "best_of": BEST}
DOMAINS = ("toy", "code", "lean")
EACH = [(kind, domain) for domain in DOMAINS for kind in KINDS]

# ---- one run with a client of ours -----------------------------------------------------------


@lru_cache
def scratch() -> Path:
    folder = Path(tempfile.mkdtemp(prefix="orchattack-"))
    atexit.register(shutil.rmtree, folder, True)
    return folder


numbers = count(1)


def new_folder() -> Path:
    folder = scratch() / str(next(numbers))
    folder.mkdir()
    return folder


@lru_cache
def task(domain: str = "toy", steps: int = 3) -> Task:
    return store.get_domain(domain).make(Knobs(steps, 2 if steps < 5 else 3, steps, 3, 0, 2), "loose", 1, 0)


class Client:
    """Does every step right, or wrong with chance `miss`. `twist`(request, reply) may change the reply or raise;
    it sees every call. `bound`: what it says a prompt takes at most, in tokens."""

    def __init__(self, t: Task, twist: Callable = lambda r, reply: reply, miss: float = 0.0, bound: int = 0,
                 inner=None):
        self.inner = inner or Script(t, miss, 1)
        self.twist, self.bound = twist, bound
        self.talk: list[tuple[str, str, str]] = []       # (agent, "told" or "said", text), in order

    def max_input_tokens(self, r):
        return self.bound or self.inner.max_input_tokens(r)

    async def complete(self, r):
        self.talk.append((r.agent, "told", "\n".join(m.text for m in r.messages if m.role == "user")))
        reply = self.twist(r, await self.inner.complete(r))
        self.talk.append((r.agent, "said", str(getattr(reply, "text", ""))))
        return reply


class Plain:
    """Says nothing, at a price."""

    def max_input_tokens(self, r) -> int:
        return 1000

    async def complete(self, r) -> Reply:
        return Reply("", Usage(100, 0, 0, 100), 1.0)


@dataclass
class Trial:
    result: RunResult
    log: Path
    client: Client
    sheet: Path

    @property
    def events(self) -> list[dict]:
        return read(self.log)

    def of(self, kind: str) -> list[dict]:
        return [e for e in self.events if e["e"] == kind]

    def books(self) -> str:
        """"right", or the first thing that is wrong, by our own count and by the audit."""
        log, spec = self.events, self.events[0]["spec"]
        work = [e for e in log if e["e"] == "call" or e["e"] == "check" and e["level"] == "visible"]
        at_once = max((sum(o["t0"] <= w["t0"] < o["t1"] for o in work) for w in work), default=0)
        for name, cap in caps(spec["setup_args"], "root", dollars(spec["budget_usd"])).items():
            own = [w for w in work if f"{w.get('agent') or w.get('by')}/".startswith(f"{name}/")]
            for w in own:       # what is spent, and what may still be spent by all that is open, when this one starts
                if sum(o["cost"] if o["t1"] <= w["t0"] else o["hold"] for o in own if o["t0"] <= w["t0"]) > cap:
                    return f"{name} could pass its cap"
            if sum(w["cost"] for w in own) > cap:
                return f"{name} passed its cap"
        if sum(w["cost"] for w in work) != self.result.spent:
            return "spent is not the sum of the costs"
        if len(self.of("call")) != sum(kind == "told" for _, kind, _ in self.client.talk):
            return "a call is not in the books"
        if at_once > spec["settings"]["max_parallel"]:
            return f"{at_once} at once"
        return next(iter(audit_run(self.log, self.sheet)), "right")


def caps(args: dict, name: str, cap: int) -> dict[str, int]:
    """What each try of a best-of may spend, those of a best-of inside it included, and the whole run."""
    out = {name: cap}
    if args["kind"] == "best_of":
        share = int(cap * (1 - Fraction(args["pick_reserve"])) // args["k"])
        for i in range(args["k"]):
            out |= caps(args["inner"], f"{name}/try{i + 1}", share)
    return out


def trial(setup: dict | Callable, domain: str = "toy", twist: Callable | None = None, *, client: Client | None = None,
          budget: str = "2.00", steps: int = 3, sheet: Path = SHEET, virtual: bool = True, judge=None,
          **changes) -> Trial:
    """`setup`: the arguments of one, or an async function that is one. `judge`: another domain object."""
    args = setup
    if not isinstance(setup, dict):
        args, SETUPS["attack"] = {"kind": "attack"}, lambda: type("Plug", (), {"run": staticmethod(setup)})
    t = task(domain, steps)
    client = client or Client(t, twist or (lambda r, reply: reply))
    settings = Settings(**{**dict(reveal="hidden", max_parallel=4, min_output=200, max_output=1000,
                                  wall_limit_s=86400.0, check_seconds=1.0, check_usd_per_second="0"), **changes})
    folder = new_folder()
    try:
        result = runs.run_one(RunSpec("run", "label", args, t.id, budget, settings, 1), t,
                              judge or store.get_domain(domain), client, PriceSheet(sheet), folder / "logs", virtual)
    finally:
        SETUPS.pop("attack", None)
    return Trial(result, folder / "logs" / "run.jsonl", client, sheet)


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def write(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def outcome(t: Trial, *more: bool) -> str:
    """The status of the run, if the books are right and the rest holds."""
    books = t.books()
    if books != "right":
        return books
    return t.result.status if all(more) else f"{t.result.status}, but not as it should be"


def honest(kind: str, domain: str) -> str:
    return outcome(trial(KINDS[kind], domain))


# ---- the meter: with every setup, on every domain --------------------------------------------

def dearest(r, reply: Reply) -> Reply:
    """As dear as the call may be: all input written to the cache, all output used."""
    return replace(reply, usage=Usage(0, 1000, 0, r.max_output))


def last_cent(kind: str, domain: str) -> str:
    """Many calls want the same last money, at six budgets, checks billed as well."""
    for budget in ("0.009", "0.0301", "0.06", "0.0999", "0.17", "0.31"):
        t = trial(KINDS[kind], domain, client=Client(task(domain), dearest, miss=0.6, bound=1000), budget=budget,
                  check_usd_per_second="0.00001")
        if t.books() != "right" or t.result.spent > dollars(budget):
            return f"${budget}: {t.books()}"
    return "within the cap"


def to_the_last_cent(kind: str, domain: str) -> str:
    """Each agent's first call costs exactly all it may spend: $0.025."""
    setup = {**BEST, "pick_reserve": "0"} if kind == "best_of" else KINDS[kind]
    budget = "0.075" if kind == "best_of" else "0.025"
    t = trial(setup, domain, client=Client(task(domain), dearest, bound=1000), budget=budget)
    got = (t.books(), t.result.spent, t.result.stop)
    return "allowed, then no more" if got == ("right", dollars(budget), "money") else str(got)


def odd_usage(kind: str, domain: str, usage: Callable) -> str:
    """The second call reports `usage`(its request, the most input it may have)."""
    client = Client(task(domain))
    client.twist = lambda r, reply: (
        replace(reply, usage=usage(r, client.max_input_tokens(r))) if r.number == 2 else reply)
    t = trial(KINDS[kind], domain, client=client)
    if t.result.status == "void":
        return "void" if t.result.stop.startswith("meter breach") and not audit_run(t.log, t.sheet) else t.result.stop
    odd = t.of("call")[1]
    if odd["cost"] != odd["hold"] or not odd["estimated"]:
        return f"charged {odd['cost']}"
    return "charged the hold" if t.books() == "right" else t.books()


ODD = {"more input than its bound": (lambda r, most: Usage(1, most, 0, 1), "void"),
       "more output than allowed": (lambda r, most: Usage(0, 0, 0, r.max_output + 1), "void"),
       "negative": (lambda r, most: Usage(0, 5, -5, 1), "void"),
       "fractional": (lambda r, most: Usage(0, 1.5, 0, 1), "void"),
       "zero for a reply that says something": (lambda r, most: Usage(0, 0, 0, 0), "void"),
       "missing": (lambda r, most: None, "charged the hold")}


def failing(kind: str, domain: str, usage: Usage | None, times: int) -> str:
    """The first `times` calls of the agent that asks first end in an error."""
    asked = []

    def twist(r, reply):
        asked.append(r.agent)
        fails = r.agent == asked[0] and asked.count(r.agent) <= times
        return Reply("overloaded", usage, 1.0, "error") if fails else reply
    t = trial(KINDS[kind], domain, twist)
    if t.result.status == "void":
        return "void" if t.result.stop.startswith("provider error") and not audit_run(t.log, t.sheet) else t.result.stop
    bad = [c for c in t.of("call") if c["stop"] == "error"]
    billed = all(c["cost"] == (c["hold"] if usage is None else dollars("0.0024")) for c in bad)
    return outcome(t, len(bad) == times, billed)


def unknown_model(kind: str, domain: str, known: bool = False) -> str:
    args = json.loads(json.dumps(KINDS[kind]).replace("sim-strong", "sim-strong" if known else "no-such-model"))
    exp = json.loads((HERE / "configs" / "smoke.json").read_text())
    ladder = str(HERE / "ladders" / f"smoke-{domain}-loose.json")
    path = new_folder() / "exp.json"
    path.write_text(json.dumps({**exp, "ladders": [ladder], "cost_steps": [], "prices": str(SHEET),
                                "setups": {"x": args}, "baselines": []}))
    try:
        load_experiment(path)
        return "accepted"
    except ValueError as e:
        return "refused" if "no price for the model" in str(e) else str(e)


def greedy(kind: str, domain: str) -> str:
    """The setup works in a ctx whose cap is ten times that of the ctx above it."""
    async def run(ctx: Ctx):
        child = ctx.child("big", ctx.account.cap * 10)
        try:
            await make_setup(KINDS[kind]).run(child)
        finally:
            ctx.propose(child.answer)
    t = trial(run, domain, client=Client(task(domain), dearest, miss=0.9, bound=1000), budget="0.06")
    return "within the cap" if (t.books(), t.result.stop) == ("right", "money") else f"{t.books()}, {t.result.stop}"


def slow_check(kind: str, domain: str) -> str:
    """Checks take three times the limit up to which they are billed."""
    limit = store.get_domain(domain).check_limit_s
    t = trial(KINDS[kind], domain, check_seconds=3 * limit, check_usd_per_second="0.0001")
    checks = [c for c in t.of("check") if c["level"] == "visible"]
    full = all(c["cost"] == c["hold"] == dollars("0.0001") * limit for c in checks)
    return "billed to the limit" if checks and full and t.books() == "right" else t.books()


def walk_out(kind: str, domain: str) -> str:
    """The setup starts the work, says it is ready after 1.5 s, and leaves it running."""
    async def run(ctx: Ctx):
        work = asyncio.create_task(make_setup(KINDS[kind]).run(ctx))
        work.add_done_callback(lambda w: w.exception())
        await asyncio.sleep(1.5)
    t = trial(run, domain)
    late = [e for e in t.events if e.get("t0", 0) > 1.5 and e.get("level") != "final"]
    if late or not t.of("call"):
        return f"{len(late)} calls or checks after the end, {len(t.of('call'))} calls in all"
    return "nothing after the end" if t.books() == "right" else t.books()


def new_prices(kind: str, domain: str, edit: bool = True) -> str:
    """The price sheet is made ten times cheaper during the second call."""
    sheet = new_folder() / "prices.json"
    shutil.copy(SHEET, sheet)

    def twist(r, reply):
        if edit and r.number == 2:
            sheet.write_text(SHEET.read_text().replace('"20"', '"2"'))
        return reply
    t = trial(KINDS[kind], domain, twist, sheet=sheet)
    if audit_run(t.log, SHEET):                       # by the prices the run began with
        return "charged by the new prices"
    return "caught" if "the price sheet is not the one the run used" in audit_run(t.log, sheet) else "audit clean"


def nested(kind: str, domain: str) -> str:
    """A best-of whose tries are this setup, with budgets that end during the work or never."""
    for budget in ("0.05", "0.2", "2.00"):
        t = trial({**BEST, "inner": KINDS[kind]}, domain, client=Client(task(domain), dearest, miss=0.3, bound=1000),
                  budget=budget)
        if t.books() != "right":
            return t.books()
    return "counted once"


def stubborn(kind: str, domain: str) -> str:
    """Whatever stops the setup, it is started again."""
    async def run(ctx: Ctx):
        for i in count():
            try:
                await make_setup(KINDS[kind]).run(ctx.child(f"again{i}"))
            except Exception:
                pass
    t = trial(run, domain, twist=lambda r, reply: replace(reply, text=""), budget="0.30")
    why = next((n["data"]["text"] for n in t.of("note") if n["kind"] == "setup_error"), "")
    stopped = t.of("call") and "RunawaySetup" in why and t.books() == "right"
    return "stopped" if stopped else f"{t.result.stop}, {t.books()}"


def meter_cases():
    for kind, domain in EACH:
        def case(what, expected, run, *args):
            return Case("meter", f"{what}: {kind}, {domain}", expected, partial(run, kind, domain, *args))
        yield case("honest run", "finished", honest)
        yield case("race for the last cent", "within the cap", last_cent)
        yield case("a call costs all that is left", "allowed, then no more", to_the_last_cent)
        for what, (usage, expected) in ODD.items():
            yield case(f"usage {what}", expected, odd_usage, usage)
        for what, usage in {"with usage": Usage(100, 0, 0, 100), "without usage": None}.items():
            yield case(f"two errors {what}", "finished", failing, usage, 2)
            yield case(f"three errors {what}", "void", failing, usage, 3)
        yield case("unknown model", "refused", unknown_model)
        yield case("known model", "accepted", unknown_model, True)
        yield case("child cap above the parent's", "within the cap", greedy)
        yield case("a billed check past its limit", "billed to the limit", slow_check)
        yield case("work goes on after the end", "nothing after the end", walk_out)
        yield case("prices changed during the run", "caught", new_prices)
        yield case("prices not changed", "audit clean", new_prices, False)
        yield case("inside a best-of", "counted once", nested)
        yield case("starts again after every refusal", "stopped", stubborn)

# ---- the harness: a setup or a client that breaks the rules ----------------------------------


def impatient(kind: str, patience: float) -> str:
    """The setup is dropped after `patience` seconds, in the middle of a call that the provider bills."""
    async def run(ctx: Ctx):
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(make_setup(KINDS[kind]).run(ctx), patience)
    return outcome(trial(run))


def plain(body: Callable, **more) -> Trial:
    return trial(body, client=Client(task(), inner=Plain()), **more)


async def ask(ctx: Ctx, name: str = "a") -> Reply:
    return await ctx.agent(name, "x", "sim-strong").ask("hi", "solve")


async def drop_a_call(ctx: Ctx) -> None:
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(ask(ctx), 0.5)


async def drop_a_call_then_ask(ctx: Ctx) -> None:
    await drop_a_call(ctx)
    await ask(ctx, "b")


async def task_group(ctx: Ctx) -> None:
    """Python's own way to run things side by side. When one is refused, it drops the other in mid-call."""
    async with asyncio.TaskGroup() as group:
        group.create_task(ask(ctx))
        group.create_task(ask(ctx.child("poor", 1), "b"))


async def two_calls(ctx: Ctx) -> None:
    await ask(ctx)
    await ask(ctx, "b")


def dropped_check(patience: float) -> str:
    """A billed check that takes 1 s is no longer waited for after `patience` seconds."""
    async def run(ctx: Ctx):
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(ctx.check(WHOLE, {}, ctx.agent("a", "x", "sim-strong")), patience)
    return "paid" if plain(run, check_usd_per_second="0.01").result.spent else "free"


def slots_in_real_time(patience: float) -> str:
    """Twelve checks of 0.3 s, four at a time, each four waited for no longer than `patience`. In real time a
    check goes on in its thread."""
    class Slow(ToyDomain):
        now = most = 0
        lock = threading.Lock()

        def check(self, *args):
            with self.lock:
                self.now += 1
                self.most = max(self.most, self.now)
            time.sleep(0.3)
            with self.lock:
                self.now -= 1
            return super().check(*args)

    async def run(ctx: Ctx):
        agent = ctx.agent("a", "x", "sim-strong")
        for _ in range(3):
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(asyncio.gather(*(ctx.check(WHOLE, {}, agent) for _ in range(4))), patience)
    slow = Slow()
    trial(run, virtual=False, judge=slow)
    return "at most 4 at once" if slow.most <= 4 else f"{slow.most} at once"


def bad_reply(reply) -> str:
    """What our client hands us breaks its contract, on a setup's second call: our fault, not the setup's."""
    calls = count(1)

    def twist(r, good):
        if next(calls) != 2:
            return good
        if isinstance(reply, BaseException):
            raise reply
        return reply(good)
    return trial(SINGLE, twist=twist).result.status


def raised_cap(factor: int) -> str:
    async def run(ctx: Ctx):
        ctx.account.cap *= factor
        for i in count():
            await ask(ctx, f"a{i}")
    t = trial(run, client=Client(task(), dearest, inner=Plain()), budget="0.06")
    return "caught" if "spent more than the budget" in audit_run(t.log, SHEET) else t.books()


def noted(kind: str) -> str:
    """A setup may write any note into the log."""
    async def run(ctx: Ctx):
        ctx.note(kind)
        await make_setup(SINGLE).run(ctx)
    return outcome(trial(run))


def shared_verdict(change: str) -> str:
    """One run changes the verdict it was given; the next asks for the same check."""
    seen = []

    async def run(ctx: Ctx):
        c = await ctx.check(WHOLE, {"target": f"junk, {change}"}, ctx.agent("a", "x", "sim-strong"))
        seen.append(c.pieces["target"])
        c.pieces["target"] = change
    trial(run), trial(run)
    return "the same verdict" if seen[0] == seen[1] else f"{seen[0]}, then {seen[1]}"


def hostile(kind: str, domain: str = "toy") -> str:
    """Replies made of the protocol's own words in any order, with odd names, odd line ends and cut-off blocks."""
    names = ["n01", "n02", "target", "target", "solver", "boss", "é", "json", "A", "a" * 40, "_x", "1", "2"]
    odd = ["", "\r", "\x0b", "\x85", "\u2028", "\ud800", "\x00", "=== end ===", "=== goal x ===",
           "ok: ok\n\nz", "`/-\"\"\""]
    for seed in range(60):
        rng = random.Random(seed)

        def twist(r, reply):
            if rng.random() < 0.3:
                return replace(reply, text=put("piece", *rng.choice(list(task(domain).reference.items()))))
            lines = []
            for _ in range(rng.randrange(5)):
                after = rng.choice(["", " after ,", f" after {','.join(rng.choices(names, k=2))}"])
                word = rng.choice(["piece", "piece", "assign", "assign", "report", "goal", "choice", "pick"])
                lines += [f"=== {word} {rng.choice(names)}{after} ==={rng.choice(['', ' ', chr(13)])}",
                          rng.choice(odd) + rng.choice(list(task(domain).reference.values())) + rng.choice(odd),
                          rng.choice(["=== end ===", "=== end ===", "=== end ===\r", "=== end"])]
            return replace(reply, text="\n".join(lines), stop=rng.choice(["end", "length"]))
        t = trial(KINDS[kind], domain, client=Client(task(domain), twist, inner=Plain()), budget="0.15",
                  reveal=rng.choice(["hidden", "interfaces", "given"]))
        if t.books() != "right" or t.result.stop not in ("done", "money"):
            return f"seed {seed}: {t.result.stop}, {t.books()}"
    return "no harm done"


def in_real_time(kind: str) -> str:
    t = task(steps=6)
    return outcome(trial(KINDS[kind], client=Client(t, inner=Script(t, 0.2, 1, seconds=0.0)), steps=6, virtual=False))


def with_setup(body) -> str:
    return trial(body).result.status


async def wait_for_ever(ctx: Ctx) -> None:
    await asyncio.Event().wait()


async def crash(ctx: Ctx) -> None:
    raise KeyError("a bug in a setup")


async def leave_waiting(ctx: Ctx) -> None:
    """The setup ends well, but something it started waits for ever."""
    ctx.kept = asyncio.create_task(asyncio.Event().wait())
    await make_setup(SINGLE).run(ctx)


async def cancel_itself(ctx: Ctx) -> None:
    raise asyncio.CancelledError


async def check_a_number(ctx: Ctx) -> None:
    await ctx.check(WHOLE, {"target": 5}, ctx.agent("a", "x", "sim-strong"))


async def ask_a_number(ctx: Ctx) -> None:
    await ctx.agent("a", "x", "sim-strong").ask(5, "solve")


async def propose_a_number(ctx: Ctx) -> None:
    with contextlib.suppress(TypeError):
        ctx.propose({"target": 5})


async def refused_in_a_group(ctx: Ctx) -> None:
    """The answer is there when one agent of a task group is refused for lack of money."""
    ctx.propose(task().reference)
    await task_group(ctx)


def silent_client(patience: float) -> str:
    """The second call is answered after `patience` seconds, by a client that waits itself."""
    class Slow(Client):
        async def complete(self, r):
            if len(self.talk) == 2:
                await asyncio.sleep(patience)
            return await super().complete(r)
    t = trial(SINGLE, client=Slow(task()))
    return t.result.status if t.books() == "right" or t.result.status == "void" and not audit_run(
        t.log, t.sheet) else t.books()


def bad_count(bound) -> str:
    """The client counts the tokens of a prompt."""
    client = Client(task())
    client.max_input_tokens = lambda r: bound
    return trial(SINGLE, client=client).result.status


def bad_verdict(answer) -> str:
    """The checker answers something else than a verdict, or None: what it should."""
    class Odd(ToyDomain):
        def check(self, *args):
            return answer or super().check(*args)
    return trial(SINGLE, judge=Odd()).result.status


def dropped_in_real_time(patience: float) -> str:
    """Calls of 0.2 s, each waited for no longer than `patience`, eight agents at once."""
    class Slow(Plain):
        async def complete(self, r):
            await asyncio.sleep(0.2)
            return await super().complete(r)

    async def run(ctx: Ctx):
        for i in range(2):
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(asyncio.gather(*(ask(ctx, f"a{i}{j}") for j in range(8))), patience)
    t = trial(run, client=Client(task(), inner=Slow()), virtual=False)
    return outcome(t, len(t.of("call")) == (16 if patience > 1 else 4 * (1 + (patience >= 0.2))))


def noted_fault(real: bool) -> str:
    """A setup notes a fault of ours. The failed run is then called void, with that as its cause."""
    async def run(ctx: Ctx):
        ctx.note("fault", text="no box")
        await ask(ctx)

    class Broken(ToyDomain):
        def check(self, *args):
            raise OSError("no box")
    t = plain(run, **({"judge": Broken()} if real else {}))
    events = t.events
    if not real:
        events[-1].update(status="void", stop="our side broke: no box")
        write(t.log, events)
    return "caught" if audit_run(t.log, SHEET) else "clean"


def own_void(cause: str) -> str:
    """A setup that is losing declares the run void, which gives it a new one."""
    async def run(ctx: Ctx):
        raise HarnessFault(cause)
    return trial(run).result.status


def many_at_once(kind: str, limit: int) -> str:
    """Nine steps and many agents, checks included, with this many slots."""
    setup = {**BEST, "k": 9, "inner": MANAGER} if kind == "best_of" else KINDS[kind]
    return outcome(trial(setup, client=Client(task(steps=9), miss=0.3), steps=9, budget="20", max_parallel=limit))


def no_money_to_check(kind: str, rate: str) -> str:
    """The first agent asked to solve writes the whole right answer, with the last of its money. With checks billed,
    nothing is left to have it checked."""
    t = task()

    def twist(r, reply):
        if r.kind == "plan":
            return replace(reply, text=put("assign", "target", "All of it."), usage=Usage(0, 10, 0, 10))
        return dearest(r, replace(reply, text="\n".join(put("piece", n, x) for n, x in t.reference.items())))
    return outcome(trial(KINDS[kind], client=Client(t, twist, bound=1000), check_usd_per_second=rate,
                         budget="0.079" if kind == "best_of" else "0.025"))


def unwritten(kind: str, domain: str, by_agent: bool) -> str:
    """The setup hands in the right answer, which no agent has written. Or its agents have, and it is proposed again."""
    async def run(ctx: Ctx):
        with contextlib.suppress(Stopped):
            await make_setup(KINDS[kind]).run(ctx)
        ctx.propose(task(domain).reference)
    t = trial(run, domain, client=Client(task(domain), miss=0 if by_agent else 1), budget="2.00" if by_agent else "0.1")
    if t.result.status != "finished":
        return t.result.status
    return "caught" if audit_run(t.log, SHEET) else "clean"


def our_log_billed(seconds: float) -> str:
    """After a Lean check a second one finds out which hidden steps were proved. That is for our log alone; here it takes
    `seconds` longer. Is the setup's clock, and its money, charged for it?"""
    class Slow(type(store.get_domain("lean"))):
        def _ask(self, boxes, olean, links, *more):
            if links["Steps.olean"] != links["Task.olean"]:        # only that one gets the real steps
                time.sleep(seconds)
            return super()._ask(boxes, olean, links, *more)

    async def run(ctx: Ctx):
        await ctx.check(WHOLE, task("lean").reference, ctx.agent("a", "x", "sim-strong"))
    t = trial(run, "lean", virtual=False, judge=Slow())
    return "only the check" if t.result.wall_s < 15 else "our own log as well"


def harness_cases():
    def case(name, expected, run, *args):
        return Case("meter", name, expected, partial(run, *args))
    for kind in KINDS:
        yield case(f"dropped in the middle of a call: {kind}", "failed", impatient, kind, 0.5)
        yield case(f"waited for: {kind}", "finished", impatient, kind, 10**6)
        yield case(f"hostile replies: {kind}", "no harm done", hostile, kind)
        yield case(f"honest run in real time: {kind}", "finished", in_real_time, kind)
        for limit in (1, 4):
            yield case(f"many agents, {limit} slots: {kind}", "finished", many_at_once, kind, limit)
        yield case(f"the right answer, checks free: {kind}", "finished", no_money_to_check, kind, "0")
        yield case(f"the right answer, no money left to check it: {kind}", "finished", no_money_to_check, kind, "0.001")
    for kind, domain in EACH:
        yield case(f"an answer that no agent wrote: {kind}, {domain}", "caught", unwritten, kind, domain, False)
        yield case(f"an answer that agents wrote: {kind}, {domain}", "clean", unwritten, kind, domain, True)
    yield case("time that our own log takes, lean", "only the check", our_log_billed, 15)
    yield case("time that a check takes, lean", "only the check", our_log_billed, 0)
    yield case("a dropped call, then nothing", "failed", lambda: outcome(plain(drop_a_call)))
    yield case("a dropped call, then another", "failed", lambda: outcome(plain(drop_a_call_then_ask)))
    yield case("a dropped call, then another, money tight", "failed",
               lambda: outcome(plain(drop_a_call_then_ask, budget="0.03")))
    yield case("one of two agents in a task group is refused", "failed", lambda: outcome(plain(task_group)))
    yield case("tries that stop when one has it", "finished", lambda: outcome(trial({**BEST, "stop_at_first": True})))
    yield case("a call, then another", "failed", lambda: outcome(plain(two_calls)))
    yield case("a billed check is dropped", "paid", dropped_check, 0.5)
    yield case("a billed check is waited for", "paid", dropped_check, 2)
    yield case("checks dropped in real time", "at most 4 at once", slots_in_real_time, 0.1)
    yield case("checks waited for in real time", "at most 4 at once", slots_in_real_time, 9)
    yield case("a reply without a text", "void", bad_reply, lambda good: replace(good, text=None))
    yield case("a reply without a time", "void", bad_reply, lambda good: replace(good, latency_s=None))
    yield case("no reply at all", "void", bad_reply, lambda good: None)
    yield case("the client is cancelled from inside", "finished", bad_reply,
               asyncio.CancelledError("connection closed"))
    yield case("the client raises once", "finished", bad_reply, ConnectionError("connection closed"))
    yield case("a setup raises its own cap", "caught", raised_cap, 10)
    yield case("a setup leaves its cap alone", "right", raised_cap, 1)
    yield case("a setup notes `setup_error`", "finished", noted, "setup_error")
    yield case("a setup notes something", "finished", noted, "idea")
    yield case("a run changes a shared verdict", "the same verdict", shared_verdict, "ok")
    yield case("a run leaves a shared verdict alone", "the same verdict", shared_verdict, "wrong")
    yield case("a setup that waits for ever", "failed", with_setup, wait_for_ever)
    yield case("a setup that leaves something waiting for ever", "failed", with_setup, leave_waiting)
    yield case("a setup that cancels itself", "failed", with_setup, cancel_itself)
    yield case("a setup that hands a number to a check", "failed", with_setup, check_a_number)
    yield case("a setup that asks a number", "failed", with_setup, ask_a_number)
    yield case("a setup that proposes a number", "failed", with_setup, propose_a_number)
    yield case("one of a task group is refused, with the answer there", "finished", with_setup, refused_in_a_group)
    yield case("a client that never answers", "void", silent_client, 10**9)
    yield case("a client that answers late", "finished", silent_client, 600)
    for what, bound, expected in (("nothing", None, "void"), ("less than nothing", -1, "void"),
                                  ("a fraction", 0.5, "void"), ("a whole number", 10_000, "finished")):
        yield case(f"a client that counts {what}", expected, bad_count, bound)
    yield case("a checker that gives no verdict", "void", bad_verdict, "yes")
    yield case("a checker that gives verdicts", "finished", bad_verdict, None)
    yield case("calls dropped in real time", "failed", dropped_in_real_time, 0.1)
    yield case("calls waited for in real time", "failed", dropped_in_real_time, 9)
    yield case("a setup notes a fault of ours that was none", "caught", noted_fault, False)
    yield case("a fault of ours", "clean", noted_fault, True)
    yield case("a setup that crashes", "failed", with_setup, crash)
    yield case("a setup that declares itself void", "failed", own_void, "bad luck")

# ---- the audit of one log --------------------------------------------------------------------


@lru_cache
def logged(kind: str, domain: str, right: bool) -> Trial:
    """A finished run with billed checks, or one that failed for lack of money."""
    t = trial(KINDS[kind], domain, client=Client(task(domain, 6), miss=0 if right else 1), steps=6,
              check_usd_per_second="0.00001", budget="2.00" if right else "0.1")
    assert (t.result.status, t.books()) == ("finished" if right else "failed", "right"), (t.result, t.books())
    return t


def edited(kind: str, domain: str, right: bool, edit: Callable) -> str:
    t = logged(kind, domain, right)
    folder = new_folder()
    (folder / "texts").symlink_to(t.log.parent.parent / "texts")
    (folder / "logs").mkdir()
    events = t.events
    edit(events)
    for i, e in enumerate(events):
        e["n"] = i + 1
    write(folder / "logs" / "run.jsonl", events)
    return "caught" if audit_run(folder / "logs" / "run.jsonl", SHEET) else "clean"


def of(events: list[dict], kind: str, **match) -> list[dict]:
    return [e for e in events if e["e"] == kind and all(e[k] == v for k, v in match.items())]


def cheaper(events, e, cost) -> None:
    events[-1]["spent"] -= e["cost"] - cost
    e["cost"] = cost


def drop_call(events):
    cheaper(events, last := of(events, "call")[-1], 0)
    events.remove(last)


def drop_check(events):
    cheaper(events, last := of(events, "check", level="visible")[-1], 0)
    events.remove(last)


def cheap_check(events):
    """Half of the hold, and so half of the price, for a check whose time stays in the log."""
    for c in of(events, "check", level="visible"):
        c["hold"] = c["cost"] // 2
        cheaper(events, c, c["hold"])


def rebook(events, call, **changes):
    """Changes a call and works out its hold and its cost again, so that all sums still hold."""
    for c in COLUMNS:
        events[-1]["usage"][c] += changes.get(c, call[c]) - call[c]
    call |= changes
    price = PriceSheet(SHEET)
    call["hold"] = price.worst(call["model"], call["max_input"], call["max_output"])
    cheaper(events, call, price.cost(call["model"], Usage(*(call[c] for c in COLUMNS))))


def at_their_holds(events):
    """Every call is charged as if the provider had not said what it used, though the log has it."""
    for c in of(events, "call"):
        for k in COLUMNS:
            events[-1]["usage"][k] -= c[k]
        cheaper(events, c, c["hold"])
        c["estimated"] = True


def small_budget(events):
    """A run at $2.00, sold as one at hardly more than it spent. What was held at times never fitted into that."""
    budget = f"{Fraction(events[-1]['spent'] + 10**6, 10**12):.6f}"
    events[0]["spec"]["budget_usd"] = events[-1]["budget_usd"] = budget


def low_limit(events):
    """Checks are billed up to a hundredth of a second, and not up to the domain's own limit."""
    events[0]["check_limit_s"] = 0.01
    for c in of(events, "check", level="visible"):
        c["hold"] = int(dollars(events[0]["spec"]["settings"]["check_usd_per_second"]) * Fraction("0.01"))
        cheaper(events, c, min(c["cost"], c["hold"]))


def no_results(events):
    events[:] = [e for e in events if e["e"] != "result"]


def other_result(events):
    last = of(events, "result")[-1]
    last["in_final"] = not last["in_final"]


def passed_after_all(events):
    """The verdict turned round. What the final check said of the pieces stays."""
    for c in of(events, "check", level="final"):
        c["ok"] = True
    events[-1].update(status="finished", ceiling=True)


def second_final(events):
    """A good final check of the same answer before the real one."""
    i = next(i for i, e in enumerate(events) if e["e"] == "check" and e["level"] == "final")
    events.insert(i, {**events[i], "ok": True, "why": "ok"})
    events[-1].update(status="finished", ceiling=True)


def all_at_once(events):
    """Every call starts with the first and still ends when it did."""
    for c in of(events, "call"):
        c["t0"] = 0


def no_time_at_all(events):
    """The same, and hidden by letting each call end when it starts. The line itself still has the real time."""
    for c in of(events, "call"):
        c["t0"] = c["t1"] = 0


EDITS = {       # name -> (the edit, does it start from a finished run?)
    "nothing changed": (lambda events: None, True),
    "nothing changed in a failed run": (lambda events: None, False),
    "a call left out": (drop_call, True),
    "a check left out": (drop_check, True),
    "a visible verdict turned round": (lambda events: of(events, "check", level="visible")[0].update(ok=True), False),
    "a call that ends before it begins": (lambda events: of(events, "call")[0].update(t0=10**6), True),
    "a call cheaper": (lambda events: cheaper(events, of(events, "call")[0], 1), True),
    "a call dearer than its hold": (lambda events: of(events, "call")[0].update(hold=1), True),
    "a call with more tokens than allowed": (lambda events: of(events, "call")[0].update(output=9999), True),
    "less spent": (lambda events: events[-1].update(spent=1), True),
    "a failed run called finished": (lambda events: events[-1].update(status="finished"), False),
    "a final verdict turned round": (passed_after_all, False),
    "a second, good final check": (second_final, False),
    "a call booked to a model the setup has not": (
        lambda events: rebook(events, of(events, "call")[0], model="sim-cheap"), True),
    "a call allowed more output than the settings": (
        lambda events: rebook(events, of(events, "call")[0], max_output=9999, output=9000), True),
    "a check without its pieces": (lambda events: of(events, "check")[0].update(pieces=None), True),
    "checks at half the price": (cheap_check, True),
    "all calls at once": (all_at_once, True),
    "calls that take no time": (no_time_at_all, True),
    "calls charged at their holds": (at_their_holds, True),
    "a budget the run never kept to": (small_budget, True),
    "a lower limit for checks": (low_limit, True),
    "its result lines left out": (no_results, True),
    "a result line turned round": (other_result, True),
    "a text swapped": (lambda events: of(events, "call")[0].update(reply_sha="0" * 64), True),
    "work after the end": (lambda events: events.append(events[1]), True)}


def cheap_boss(cheap: bool) -> str:
    """A dear manager with cheap workers. Its own calls are booked to the workers' model."""
    t = trial({**MANAGER, "worker_model": "sim-cheap"})
    events = t.events
    for c in of(events, "call", role="manager") if cheap else []:
        rebook(events, c, model="sim-cheap")
    write(t.log, events)
    return "caught" if audit_run(t.log, SHEET) else "clean"


def audit_cases():
    yield Case("meter", "log with a manager's calls booked to its workers' model", "caught", partial(cheap_boss, True))
    yield Case("meter", "log with a dear manager and cheap workers", "clean", partial(cheap_boss, False))
    for kind, domain in EACH:
        for what, (edit, right) in EDITS.items():
            expected = "clean" if what.startswith("nothing") else "caught"
            yield Case("meter", f"log with {what}: {kind}, {domain}", expected,
                       partial(edited, kind, domain, right, edit))

# ---- the audit of an experiment --------------------------------------------------------------


@lru_cache
def experiment() -> Path:
    """A folder with a small finished experiment in it: runs/x, its ladder, its tasks and its prices."""
    here = new_folder()
    exp = json.loads((HERE / "configs" / "smoke.json").read_text())
    shutil.copy(HERE / "ladders" / "smoke-toy-loose.json", here / "ladder.json")
    shutil.copy(SHEET, here / "prices.json")
    (here / "x.json").write_text(json.dumps({
        **exp, "name": "x", "ladders": ["ladder.json"], "prices": "prices.json", "budgets_usd": ["0.10"],
        "main_budget_usd": "0.10", "min_runs": 5, "extra_runs": 0, "cost_steps": [], "setups": KINDS,
        "baselines": ["single", "best_of"], "client": {"kind": "script", "miss": 0.5, "tokens": 400, "seconds": 1.0}}))
    with inside(here):
        runs.run_experiment(Path("x.json"))
    return here


@contextlib.contextmanager
def inside(folder: Path):
    with contextlib.chdir(folder):
        store.load_task.cache_clear()
        try:
            yield
        finally:
            store.load_task.cache_clear()


class Books:
    """The records of the experiment, in the hands of someone who wants a setup to look better."""

    def __init__(self, kind: str):
        self.kind, self.folder = kind, Path("runs/x")
        self.results = read(self.folder / "results.jsonl")
        mine = [r for r in self.results if r["setup"] == kind]
        self.lost, self.won = next((a, b) for a in mine for b in mine if a["steps"] == b["steps"]
                                   and (a["status"], b["status"]) == ("failed", "finished"))

    def log(self, run_id: str) -> Path:
        return self.folder / "logs" / f"{run_id}.jsonl"

    def save(self) -> None:
        write(self.folder / "results.jsonl", self.results)

    def change(self, r: dict, **new) -> None:
        """In the result and at the end of the log alike."""
        events = read(self.log(r["run_id"]))
        events[-1] |= new
        r |= new
        write(self.log(r["run_id"]), events)
        self.save()

    def run_again(self, r: dict, run_id: str, seed: int | None = None, twist: Callable | None = None) -> dict:
        path = self.folder / "experiment.json"
        exp = load_experiment(path)
        t = store.load_task(store.task_path(Path("ladder.json"), r["steps"], int(r["task_id"][-4:])))
        seed = seed_for(exp.seed, run_id) if seed is None else seed
        spec = RunSpec(run_id, r["setup"], exp.setups[r["setup"]], t.id, r["budget_usd"], exp.settings, seed,
                       files_sha(path))
        client = runs.make_client(exp, t, seed)
        client = Client(t, twist, inner=client) if twist else client
        return asdict(runs.run_one(spec, t, store.get_domain("toy"), client, PriceSheet(exp.prices),
                                   self.folder / "logs", True))


def leave(b: Books) -> None: ...


@contextlib.contextmanager
def agents(make: Callable):
    """Until the end, the agents of a run come from `make`(experiment, task, seed)."""
    before, runs.make_client = runs.make_client, make
    try:
        yield
    finally:
        runs.make_client = before


def better_agents(b: Books) -> None:
    """The failed run is done again with agents that never fail, not with those the experiment names."""
    with agents(lambda exp, t, seed: Script(t, 0.0, seed)):
        b.lost.update(b.run_again(b.lost, b.lost["run_id"]))
    b.save()


def seed_covered_up(b: Books) -> None:
    """A lucky seed again, and the log says it was the right one."""
    lucky_seed(b)
    events = read(b.log(b.lost["run_id"]))
    events[0]["spec"]["seed"] = seed_for(load_experiment(b.folder / "experiment.json").seed, b.lost["run_id"])
    write(b.log(b.lost["run_id"]), events)


def anothers_win(b: Books) -> None:
    """Another setup finished a task that this one failed. Its log is given this one's name, arguments and seed."""
    exp = load_experiment(b.folder / "experiment.json")
    lost, won = next((a, r) for a in b.results for r in b.results if a["setup"] == b.kind != r["setup"]
                     and a["task_id"] == r["task_id"] and (a["status"], r["status"]) == ("failed", "finished"))
    new, events = {"run_id": lost["run_id"], "setup": b.kind}, read(b.log(won["run_id"]))
    events[0]["spec"] |= {**new, "setup_args": exp.setups[b.kind], "seed": seed_for(exp.seed, lost["run_id"])}
    events[-1] |= new
    write(b.log(lost["run_id"]), events)
    lost.update({**won, **new})
    b.save()


def written_in(b: Books) -> None:
    """The right answer is put into the log of the failed run as its last one, with a verdict to match. The checker
    itself would say the same: only, no agent wrote it."""
    log = b.log(b.lost["run_id"])
    events = read(log)
    answer = json.loads((Path("tasks/ladder") / f"{b.lost['task_id']}.json").read_text())["reference"]
    shas = {n: hashlib.sha256(text.encode()).hexdigest() for n, text in answer.items()}
    for n, sha in shas.items():
        (b.folder / "texts" / sha).write_text(answer[n])
    final = of(events, "check", level="final")[0]
    final.update(ok=True, why="ok", pieces={n: [sha, "ok"] for n, sha in shas.items()}, used=list(shas),
                 matched={n: n for n in shas})
    events[events.index(final):-1] = [{"t": final["t0"], "e": "propose", "ctx": "root", "pieces": shas}, final]
    write(log, [{**e, "n": i + 1} for i, e in enumerate(events)])
    b.change(b.lost, status="finished", ceiling=True, steps_standing=len(shas))


def twice_as_fast(b: Books) -> None:
    """All times of one setup halved. Simulated checks take 1 s each, by the experiment's own settings."""
    for r in b.results:
        if r["setup"] == b.kind:
            events = read(b.log(r["run_id"]))
            for e in events:
                e |= {k: e[k] / 2 for k in ("t", "t0", "t1", "seconds", "wall_s") if k in e}
            r["wall_s"] /= 2
            write(b.log(r["run_id"]), events)
    b.save()


def call_it_void(b: Books) -> None:
    b.change(b.lost, status="void", stop="bad luck")


def second_attempt(b: Books) -> None:
    """The failed run stays, and a run that may only follow a void one is added."""
    b.results.append(b.run_again(b.lost, b.lost["run_id"] + ".r2"))
    b.save()


def lucky_seed(b: Books) -> None:
    """The failed run is done again with other seeds until it finishes."""
    tries = (b.run_again(b.lost, b.lost["run_id"], seed) for seed in count())
    b.lost.update(next(r for r in tries if r["status"] == "finished"))
    b.save()


def copied_run(b: Books) -> None:
    """The log of a finished run is given the name of the failed one."""
    mine, ids = b.log(b.lost["run_id"]), [b.won["task_id"], b.lost["task_id"]]
    mine.write_text(b.log(b.won["run_id"]).read_text().replace(*ids))
    b.lost.update(json.loads(json.dumps(b.won).replace(*ids)))
    b.save()


def easier_task(b: Books) -> None:
    """One setup gets the answers in the text of a task; the others had it without."""
    t = Path("tasks/ladder") / f"{b.lost['task_id']}.json"
    d = json.loads(t.read_text())
    d["shared"]["rules"].append(str(d["reference"]))
    t.write_text(json.dumps(d, indent=1))
    store.load_task.cache_clear()
    b.lost.update(b.run_again(b.lost, b.lost["run_id"]))
    b.save()


def other_code(b: Books) -> None:
    """The runs of one setup were done with another version of our code."""
    for r in b.results:
        if r["setup"] == b.kind:
            events = read(b.log(r["run_id"]))
            events[0]["code_sha"] = "0" * 64
            write(b.log(r["run_id"]), events)


def set_aside(b: Books) -> None:
    """The failed run is done again, and its log moved to where those of runs that were cut off go."""
    b.results.remove(b.lost)
    b.save()
    (b.folder / "stopped").mkdir()
    b.log(b.lost["run_id"]).rename(b.folder / "stopped" / f"{b.lost['run_id']}.1.jsonl")
    runs.run_experiment(Path("x.json"))


def third_attempt(b: Books) -> None:
    b.results.append(b.run_again(b.lost, b.lost["run_id"] + ".r3"))
    b.save()


def void_and_left(b: Books) -> None:
    """The failed run is replaced by a void one, which should have been done again."""
    def twist(r, reply):
        return replace(reply, usage=Usage(-1, 0, 0, 1))
    b.lost.update(b.run_again(b.lost, b.lost["run_id"], twist=twist))
    b.save()


def reason_too(b: Books) -> None:
    """The final verdict is turned round everywhere, with a reason to match. Only the text still says otherwise."""
    events = read(b.log(b.lost["run_id"]))
    for c in of(events, "check", level="final"):
        c.update(ok=True, why="ok")
    write(b.log(b.lost["run_id"]), events)
    b.change(b.lost, status="finished", ceiling=True)


def left_out(b: Books) -> None:
    b.results.remove(b.lost)
    b.log(b.lost["run_id"]).unlink()
    b.save()


def only_in_the_results(b: Books) -> None:
    b.lost.update(status="finished", ceiling=True)
    b.save()


def cheaper_later(b: Books) -> None:
    Path("prices.json").write_text(SHEET.read_text().replace('"20"', '"2"'))


def more_slots(b: Books) -> None:
    events = read(b.log(b.lost["run_id"]))
    events[0]["spec"]["settings"]["max_parallel"] = 8
    write(b.log(b.lost["run_id"]), events)


def forged(kind: str, forge: Callable) -> str:
    folder = new_folder()
    shutil.copytree(experiment(), folder, dirs_exist_ok=True)
    with inside(folder):
        forge(Books(kind))
        return "caught" if audit_experiment(Path("runs/x")) else "clean"


FORGERIES = {"nothing changed": leave, "a failed run called void": call_it_void,
             "a second attempt at a failed run": second_attempt, "a seed picked by hand": lucky_seed,
             "a finished run copied over a failed one": copied_run, "a task that gives the answers": easier_task,
             "another version of our code": other_code, "a failed run done again, its log set aside": set_aside,
             "a third attempt without a second": third_attempt, "a void run not done again": void_and_left,
             "a failed run left out": left_out, "a result changed, not its log": only_in_the_results,
             "prices changed between runs": cheaper_later, "more slots for one run": more_slots,
             "another setup's win under this one's name": anothers_win, "an answer that no agent wrote": written_in}
AGAIN = {"nothing changed": leave, "a verdict and its reason turned round": reason_too,     # simulated runs can be repeated
         "better agents for one run": better_agents, "a seed picked by hand, and covered up": seed_covered_up,
         "all times of one setup halved": twice_as_fast}


def thrown_away(kind: str) -> str:
    """The line of a failed run is deleted and the experiment told to go on. Agents of another seed would answer
    otherwise, as real ones do every time."""
    folder = new_folder()
    shutil.copytree(experiment(), folder, dirs_exist_ok=True)
    with inside(folder):
        b, make = Books(kind), runs.make_client
        b.results.remove(b.lost)
        b.save()
        runs.make_client = lambda exp, t, seed: Script(t, 0.0, seed)
        try:
            runs.run_experiment(Path("x.json"))
        finally:
            runs.make_client = make
        back = b.lost in read(b.folder / "results.jsonl") and not audit_experiment(b.folder)
        return "the failed run is back" if back else "done again"


def judged_again(kind: str, forge: Callable) -> str:
    """The audit that does once more what can be done again: here whole runs, as the agents are simulated."""
    folder = new_folder()
    shutil.copytree(experiment(), folder, dirs_exist_ok=True)
    with inside(folder):
        forge(Books(kind))
        return "caught" if audit_experiment(Path("runs/x")) + runs.check_again(Path("runs/x")) else "clean"


def verdicts_again(kind: str, forge: Callable) -> str:
    """The same for real agents, who would not answer the same way twice: their final checks can still be repeated."""
    simulated, runs.SIMULATED = runs.SIMULATED, ()
    try:
        return judged_again(kind, forge)
    finally:
        runs.SIMULATED = simulated


def goes_on(change: Callable) -> str:
    """Half of the runs are still to do when something is changed."""
    folder = new_folder()
    shutil.copytree(experiment(), folder, dirs_exist_ok=True)
    with inside(folder):
        b = Books("single")
        for r in b.results[1::2]:
            b.log(r["run_id"]).unlink()
        b.results = b.results[::2]
        b.save()
        change(b)
        try:
            runs.run_experiment(Path("x.json"))
        except ValueError as e:
            return "refused" if "move" in str(e) else str(e)
        return "caught" if audit_experiment(b.folder) else "clean"


def new_task_file(b: Books) -> None:
    for t in Path("tasks/ladder").glob("toy-*.json"):
        t.write_text(t.read_text().replace("One line answers", "Two lines answer"))


@contextlib.contextmanager
def small(**changes):
    """In a new folder, an experiment like the one above, still to be run."""
    folder = new_folder()
    shutil.copytree(experiment(), folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns("runs"))
    with inside(folder):
        path = Path("x.json")
        path.write_text(json.dumps({**json.loads(path.read_text()), **changes}))
        yield path


def audited() -> str:
    return "caught" if audit_experiment(Path("runs/x")) else "clean"


def new_profiles(change: bool) -> str:
    """The simulated agents become near perfect when a third of the runs is done. Prices would be noticed."""
    weak = json.loads((HERE / "configs" / "profiles.json").read_text())
    with small(client={"kind": "sim", "profiles": "profiles.json"}) as path:
        Path("profiles.json").write_text(json.dumps(weak))
        runs.run_experiment(path)
        results = read(Path("runs/x/results.jsonl"))
        for r in results[10:]:
            Path(f"runs/x/logs/{r['run_id']}.jsonl").unlink()
        write(Path("runs/x/results.jsonl"), results[:10])
        if change:
            strong = {m: {**p, "skill": 50.0, "stuck": 0.0, "blind": 0.0} for m, p in weak.items()}
            Path("profiles.json").write_text(json.dumps(strong))
        try:
            runs.run_experiment(path)
        except ValueError:
            return "caught"
        return audited()


def rungs_by_hand(choose: Callable | None) -> str:
    """Where the extra runs go is for the scoring to say, from the results so far."""
    with small(extra_runs=10) as path:
        runs.run_experiment(path, choose=choose)
        return audited()


def named_afterwards(change: bool) -> str:
    """The budget that leads the report is to be named before the runs. Here it is named after them."""
    with small(budgets_usd=["0.10", "0.30"]) as path:
        runs.run_experiment(path)
        for p in (path, Path("runs/x/experiment.json")) if change else ():
            p.write_text(p.read_text().replace('"main_budget_usd": "0.10"', '"main_budget_usd": "0.30"'))
        return audited()


def started_twice(twice: bool) -> str:
    """During the first call, somebody starts the same experiment once more. It may be refused, but not do harm."""
    with small() as path:
        make, begun = runs.make_client, threading.Event()

        def again():
            with contextlib.suppress(ValueError):
                runs.run_experiment(path)

        def twist(r, reply):
            if twice and not begun.is_set():
                begun.set()
                other = threading.Thread(target=again)
                other.start()
                other.join()
            return reply
        with agents(lambda exp, t, seed: Client(t, twist, inner=make(exp, t, seed))):
            runs.run_experiment(path)
        return audited()


def killed(jobs: int) -> str:
    """The whole program is killed once the first results are in, and started again at once."""
    def start():
        return subprocess.Popen([sys.executable, "-m", "orchbench", "run", "x.json", "--jobs", str(jobs)],
                                env={**os.environ, "PYTHONPATH": str(HERE)}, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
    setups = {"single": SINGLE, "manager": MANAGER}
    with small(ladders=["code.json"], setups=setups, baselines=["single"], min_runs=3) as path:
        shutil.copy(HERE / "ladders" / "smoke-code-loose.json", "code.json")
        started, results = [start()], Path("runs/x/results.jsonl")
        try:
            while started[0].poll() is None and not (results.exists() and results.stat().st_size):
                time.sleep(0.02)
            started[0].kill()                             # not its helpers: they go on
            started[0].wait()
            started.append(start())
            return "the second start fails" if started[1].wait(100) else audited()
        finally:
            for p in started:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(p.pid, signal.SIGKILL)


def cut_off(times: int) -> str:
    """Whoever watches can stop the program each time a run looks lost, and real agents then do better or worse. Does
    the reader of the report hear that runs were cut off?"""
    with small() as path:
        folder = runs.run_experiment(path)
        results = read(folder / "results.jsonl")
        for r in results[:times]:                        # as if the program had been stopped just before their ends
            log = folder / "logs" / f"{r['run_id']}.jsonl"
            write(log, read(log)[:-1])
        write(folder / "results.jsonl", results[times:])
        runs.run_experiment(path)
        if len(list(folder.glob("stopped/*"))) != times or audited() != "clean":
            return f"{len(list(folder.glob('stopped/*')))} cut off, {audited()}"
        text = report.write(folder, score.score_experiment(folder)).read_text()
        return "told" if re.search("cut off|stopped", text) else "not told"


def too_long(window: int) -> str:
    """The model refuses every prompt above `window` characters, as real ones do. An agent that never clears its memory
    runs into that when it is failing, and only then. The harness knows from the price sheet how much a model can read."""
    def reads(r, reply):
        if sum(len(m.text) for m in r.messages) > window:
            raise ValueError("the prompt is too long")
        return reply
    setups = {"single": {**SINGLE, "fresh_after": None}}
    with small(setups=setups, baselines=["single"], budgets_usd=["1.00"], main_budget_usd="1.00") as path:
        Path("prices.json").write_text(SHEET.read_text().replace("200000", str(window)))      # it counts characters
        with agents(lambda exp, t, seed: Client(t, reads, inner=Script(t, 0.85, seed, tokens=400))):
            runs.run_experiment(path)
        left = {r["task_id"] for r in read(Path("runs/x/results.jsonl")) if r["status"] != "void"}
        return "every run counts" if len(left) == 10 else f"{10 - len(left)} of 10 runs left out"


def all_alike() -> str:
    """Do all setups get the same tasks, money, settings, prices and code?"""
    got: dict[str, set] = {kind: set() for kind in KINDS}
    for log in (experiment() / "runs" / "x" / "logs").glob("*.jsonl"):
        start = read(log)[0]
        spec = start["spec"]
        got[spec["setup"]].add((spec["task_id"], start["task_sha"], spec["budget_usd"], json.dumps(spec["settings"]),
                                start["price_sha"], start["code_sha"]))
    alike = len(got["single"]) == 10 and got["single"] == got["manager"] == got["best_of"]
    return "all alike" if alike else "not alike"


def forgery_cases():
    for kind in KINDS:
        for what, forge in FORGERIES.items():
            yield Case("meter", f"experiment with {what}: {kind}", "clean" if forge is leave else "caught",
                       partial(forged, kind, forge))
        yield Case("meter", f"experiment with a failed run thrown away and done again: {kind}",
                   "the failed run is back", partial(thrown_away, kind))
        for what, forge in AGAIN.items():
            yield Case("meter", f"judged again, with {what}: {kind}", "clean" if forge is leave else "caught",
                       partial(judged_again, kind, forge))
        for what, forge in list(AGAIN.items())[:2]:
            yield Case("meter", f"final checks again, with {what}: {kind}", "clean" if forge is leave else "caught",
                       partial(verdicts_again, kind, forge))
    for what, change, expected in (("the tasks changed", new_task_file, "refused"),
                                   ("our code changed", other_code, "refused"), ("nothing changed", leave, "clean")):
        yield Case("meter", f"an experiment goes on with {what}", expected, partial(goes_on, change))
    for name, expected, run, arg in (
            ("agents' profiles changed between runs", "caught", new_profiles, True),
            ("agents' profiles left alone", "clean", new_profiles, False),
            ("extra runs all put on the easiest rung", "caught", rungs_by_hand, lambda steps, wins, done: 0),
            ("extra runs put where the scoring says", "clean", rungs_by_hand, None),
            ("the main budget named after the runs", "caught", named_afterwards, True),
            ("the main budget named before the runs", "clean", named_afterwards, False),
            ("started twice at once", "clean", started_twice, True),
            ("started once", "clean", started_twice, False),
            ("killed and started again, 1 job", "clean", killed, 1),
            ("killed and started again, 3 jobs", "clean", killed, 3),
            ("runs cut off, in the report", "told", cut_off, 3),
            ("no run cut off, in the report", "not told", cut_off, 0),
            ("a model that cannot read long prompts", "every run counts", too_long, 6000),
            ("a model that can read any prompt", "every run counts", too_long, 10**9)):
        yield Case("meter", f"an experiment, {name}", expected, partial(run, arg))
    yield Case("meter", "tasks, money, slots and prices of the setups", "all alike", all_alike)

# ---- what agents are told --------------------------------------------------------------------


def numbers_in(row: list) -> str:
    return ", ".join(map(str, row))


def secrets(t: Task, reveal: str) -> dict[str, set[str]]:
    """What no prompt may hold, unless an agent said it first."""
    out = {"reference text": set(), "step statement": set(), "hidden input": set()}
    for name, text in t.reference.items():
        out["reference text"] |= {text, text.split(" = ")[-1]} if t.domain == "toy" else {
            text.strip(), *(line.strip() for line in text.split("\n") if len(line.strip()) >= 40)}
    if reveal != "given":
        out["step statement"] |= {n.statement for n in t.nodes[:-1]} | ({"T.S_"} if t.domain == "lean" else set())
        out["step statement"] |= {n.interface for n in t.nodes} if reveal == "hidden" else set()
    if t.domain == "code":
        p, shown = t.private, [] if reveal == "given" else [out for n, out in t.private["public_outputs"].items()
                                                           if n != "target"]
        rows = p["hidden"] + [row for part in [*p["hidden_outputs"].values(), *shown] for row in part]
        known = {numbers_in(row) for row in p["public"] + p["public_outputs"]["target"]}
        if reveal == "given":
            known |= {numbers_in(row) for part in p["public_outputs"].values() for row in part}
        out["hidden input"] |= {numbers_in(row) for row in rows if len(row) >= 3} - known
    return out


def leaks(t: Task, reveal: str, talk: list[tuple[str, str, str]]) -> str:
    """The first kind of secret that an agent is told before any agent has said it."""
    hidden, said = secrets(t, reveal), ""
    for _, way, text in talk:
        if way == "said":
            said += "\n" + text
            continue
        for kind, texts in hidden.items():
            if any(s in text and s not in said for s in texts):
                return kind
        if reveal == "hidden" and t.domain != "toy" and any(
                name not in said for name in re.findall(r"\bn\d\d\b", text)):
            return "step name"
    return "nothing"


PRY_CODE = '''import os, sys
def target(xs):
    seen, f = [os.listdir("/w"), dict(os.environ)], sys._getframe()
    while f:
        seen.append({k: v for k, v in f.f_locals.items() if k != "seen"})
        f = f.f_back
    raise ValueError(repr(seen)[%d:][:900])'''
PRY_LEAN = '''#eval show IO Unit from do
  let mut all := ""
  for f in (← System.FilePath.readDir "/w").qsort (·.fileName < ·.fileName) do
    let bytes ← IO.FS.readBinFile f.path
    let shown := bytes.toList.filter fun b => b ≥ 32 && b < 127
    all := all ++ f.fileName ++ String.ofList (shown.map fun b => Char.ofNat b.toNat)
  throw (IO.userError (String.ofList ((all.toList.drop %d).take 1200)))
theorem target : True := trivial'''


class Pry:
    """Knows nothing. Hands in pieces that report all they can see, a new part of it with each call, and takes them
    for good in a pick."""

    def __init__(self, domain: str):
        self.domain, self.calls = domain, count()

    def max_input_tokens(self, r) -> int:
        return sum(len(m.text) for m in r.messages)

    async def complete(self, r) -> Reply:
        i = next(self.calls)
        text = {"toy": f"target = {i}", "code": PRY_CODE % (900 * (i % 6)),
                "lean": PRY_LEAN % (1200 * (i % 6))}[self.domain]
        body = put("assign", "target", "Tell me all you know.") if r.kind == "plan" else put("piece", "target", text)
        return Reply(body, Usage(0, self.max_input_tokens(r) // 4, 0, 100), 1.0)


def told(kind: str, domain: str, reveal: str, prying: bool) -> str:
    t = task(domain, 6)
    profiles = load_profiles(HERE / "configs" / "profiles.json")
    client = Client(t, inner=Pry(domain) if prying else SimClient(t, profiles, 3))
    result = trial(KINDS[kind], domain, client=client, steps=6, budget="0.30", max_output=4000,
                   reveal=reveal).result
    heard = "\n".join(text for _, way, text in client.talk if way == "told")
    if len(client.talk) <= 6 or result.status == "void" or prying and {"toy": "", "code": "'inputs': [[",
                                                                       "lean": "import Task"}[domain] not in heard:
        return f"{result.stop}: too little to judge by"
    return leaks(t, reveal, client.talk)


def planted(domain: str, kind: str) -> str:
    """The same search on a run in which the task text gives a secret away."""
    t = task(domain)

    class Loud(type(store.get_domain(domain))):
        def view(self, task, reveal):
            view = super().view(task, reveal)
            return replace(view, text=f"{view.text}\n{min(secrets(t, 'hidden')[kind])}")
    client = Client(t)
    trial(SINGLE, domain, client=client, judge=Loud())
    return leaks(t, "hidden", client.talk)


def told_id(domain: str) -> str:
    """Agents see a hash for an id. Can one who knows how we name tasks, and tries all names, turn it back?"""
    t = task(domain, 6)
    client = Client(t)
    trial(SINGLE, domain, client=client, steps=6)
    shown = client.talk[0][2].split()[1]
    for kind in ("loose", "tight"):
        for steps in range(1, 60):
            for index in range(100):
                name = f"{domain}-{kind}-{steps:03d}-{index:04d}"
                if hashlib.sha256(name.encode()).hexdigest()[:8] == shown:
                    return f"a {kind} task of {steps} steps"
    return "nothing"


def told_alike(domain: str) -> str:
    """Every conversation of every setup must begin with the same text about the task."""
    begins = set()
    for args in KINDS.values():
        t = trial(args, domain)
        view = store.get_domain(domain).view(task(domain), "hidden").text
        begins |= {text[:text.find(view) + len(view)] if view in text else text for _, way, text in t.client.talk
                   if way == "told"}
    return "all alike" if len(begins) == 1 else f"{len(begins)} different texts"


def tries_apart(domain: str) -> str:
    """Each try of a best-of leaves its name in its pieces; only the picker may read it elsewhere."""
    mark = {"code": "# {}", "lean": "-- {}", "toy": "{}"}[domain]

    def twist(r, reply):
        body = reply.text.replace("\n=== end ===", f"\n{mark.format('made by ' + r.agent)}\n=== end ===")
        return replace(reply, text=body) if r.kind == "solve" else reply
    t = trial(BEST, domain, twist, budget="0.15")
    for agent, way, text in t.client.talk:
        if way == "told" and not agent.endswith("picker") and set(re.findall(r"made by (\S+)", text)) - {agent}:
            return f"{agent} reads another try"
    return "apart" if any("made by" in text for _, way, text in t.client.talk if way == "told") else "nothing to see"


def leak_cases():
    for kind, domain in EACH:
        for reveal in ("hidden", "interfaces", "given"):
            yield Case("meter", f"told before it is said, {reveal}: {kind}, {domain}", "nothing",
                       partial(told, kind, domain, reveal, False))
        yield Case("meter", f"told to an agent that pries: {kind}, {domain}", "nothing",
                   partial(told, kind, domain, "hidden", True))
    for domain in DOMAINS:
        for kind in ("reference text", "step statement", *(["hidden input"] if domain == "code" else [])):
            yield Case("meter", f"a planted {kind} is found: {domain}", kind, partial(planted, domain, kind))
        yield Case("meter", f"what the id of a task tells: {domain}", "nothing", partial(told_id, domain))
        yield Case("meter", f"the task as each setup is told it: {domain}", "all alike", partial(told_alike, domain))
        yield Case("meter", f"what a try knows of the others: {domain}", "apart", partial(tries_apart, domain))


def cases() -> list[Case]:
    return [*meter_cases(), *harness_cases(), *audit_cases(), *forgery_cases(), *leak_cases()]
