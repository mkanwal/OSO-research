"""What a setup may use: agents to ask, checks, and an answer to propose. Every call is metered here."""
from __future__ import annotations

import asyncio
import math
import random
import traceback
from dataclasses import astuple, replace
from typing import Callable

from orchbench.clock import VirtualLoop
from orchbench.money import Account, PriceSheet, dollars
from orchbench.types import (WHOLE, Check, Files, HarnessFault, Message, ModelClient, Money, Reply, Request, RunSpec,
                             Settings, Usage, View)

MAX_REFUSALS = 50                       # in one ctx, with no call admitted between them
MAX_REFUSALS_IN_RUN = 10_000            # so that opening ever new ctxs ends too
ATTEMPTS = 3                            # of a call whose provider answers with an error


class Stopped(Exception):
    """No more work in this ctx."""


class OverBudget(Stopped): ...
class OutOfTime(Stopped): ...
class TooLong(Stopped):
    """The prompt is more than the model can read. Only a cleared memory helps."""


class Enough(Stopped):
    """A sibling try already succeeded, or the run is over."""


class RunawaySetup(BaseException):
    """The setup goes on asking after every refusal. Not an Exception, so that it cannot be swallowed."""


def texts(files: Files) -> Files:
    """A copy. Anything but texts is the setup's mistake, and must not look like a fault of our checker."""
    files = dict(files)
    if not all(type(x) is str for pair in files.items() for x in pair):
        raise TypeError("pieces must be texts, by name")
    return files


def sound(reply) -> bool:
    """Is this what a client may answer? What the usage says is judged later."""
    return (isinstance(reply, Reply) and type(reply.text) is str and reply.stop in ("end", "length", "error")
            and type(reply.latency_s) in (int, float) and 0 <= reply.latency_s < math.inf
            and (reply.usage is None or isinstance(reply.usage, Usage)))


class Meter:
    """What all ctxs of one run share: the client, the clock, the slots and the log. Setups never touch it."""

    def __init__(self, spec: RunSpec, view: View, client: ModelClient, prices: PriceSheet, log,
                 judge: Callable[[str, Files, str], Check], check_limit_s: float):
        self.spec, self.view, self.client, self.prices, self.log = spec, view, client, prices, log
        self.settings: Settings = spec.settings
        self.judge = judge                                     # (goal, files, level) -> Check
        self.check_rate = dollars(spec.settings.check_usd_per_second)
        self.check_limit_s = check_limit_s
        self.loop = asyncio.get_running_loop()
        self.virtual = isinstance(self.loop, VirtualLoop)
        self.t0 = self.loop.time()
        self.slots = asyncio.Semaphore(spec.settings.max_parallel)
        self.names: set[str] = set()
        self.flights: set[asyncio.Task] = set()                # calls and checks under way
        self.calls = self.checks = self.refusals = 0
        self.usage = Usage(0, 0, 0, 0)
        self.stop: str | None = None                           # why work was last refused: "money" | "time" | "length"
        self.unspent: Money = 0
        self.fault: str | None = None
        self.passed: dict[tuple[str, str], dict] = {}          # (piece, text) called ok -> its first check

    def now(self) -> float:
        return round(self.loop.time() - self.t0, 6)

    def write(self, event: str, **fields) -> None:
        try:
            self.log.write(event, fields.get("t1", self.now()), **fields)
        except OSError as e:
            raise self.broke(e)

    def text(self, text: str) -> str:
        """Stores a text and returns its hash."""
        try:
            return self.log.text(text)
        except OSError as e:
            raise self.broke(e)

    def name(self, full: str) -> str:
        if full in self.names:
            raise ValueError(f"the name {full} is already used in this run")
        self.names.add(full)
        return full

    def fail(self, why: str) -> HarnessFault:
        self.fault = self.fault or why.replace("\n", " ")[:300]
        return HarnessFault(self.fault)

    def broke(self, e: Exception) -> HarnessFault:
        """Something of ours outside a call and a check: the disk, or the client's token counter."""
        fault = self.fail(f"our side broke: {type(e).__name__}: {e}")
        self.log.write("note", self.now(), kind="fault", data={"text": "".join(traceback.format_exception(e))})
        return fault

    async def look(self, goal: str, files: Files, level: str, by: str,
                   hold: Money = 0) -> tuple[Check, Money, float]:
        """One check, logged, what it costs and when it ended. If our side breaks it is tried once more, then the run
        is void."""
        shown = files if goal == WHOLE else {goal: files[goal]} if goal in files else {}
        for _ in range(2):
            t0, start, broke = self.now(), self.loop.time(), None
            try:
                c = (self.judge(goal, files, level) if self.virtual
                     else await asyncio.to_thread(self.judge, goal, files, level))
                if not isinstance(c, Check):
                    raise TypeError(f"the checker answered {c!r}"[:200])
            except Exception as e:
                c, broke = Check(False, f"fault: {type(e).__name__}: {e}"[:300]), traceback.format_exc()
            if self.virtual and level == "visible":
                await asyncio.sleep(self.settings.check_seconds)
            seconds, t1 = round(self.loop.time() - start, 6), self.now()
            cost = 0 if broke else min(hold, self.check_rate * round(seconds * 10**6) // 10**6)
            self.write("check", by=by, goal=goal, level=level, ok=c.ok, why=c.why,
                       pieces={n: [self.text(t), c.pieces.get(n, c.why)] for n, t in shown.items()},
                       used=list(c.used), matched=c.matched, t0=t0, t1=t1, seconds=seconds, cost=cost,
                       hold=hold)
            if not broke:
                return replace(c, seconds=seconds), cost, t1
            self.write("note", kind="fault", data={"text": broke})
        raise self.fail(f"check broke: {c.why}")


class Slot:
    """One of the run's slots. What it carries goes on to its end, and keeps the slot until then, also when the setup
    no longer waits for it: a call or check that has begun is always paid for and logged."""

    def __init__(self, meter: Meter):
        self.meter, self.work = meter, None

    async def __aenter__(self) -> Slot:
        await self.meter.slots.acquire()
        return self

    async def __aexit__(self, *_) -> None:
        if self.work and not self.work.done():
            self.work.add_done_callback(lambda _: self.meter.slots.release())
        else:
            self.meter.slots.release()

    async def carry(self, work):
        self.work = asyncio.create_task(work)
        self.meter.flights.add(self.work)
        self.work.add_done_callback(self.meter.flights.discard)
        return await asyncio.shield(self.work)


class Ctx:
    def __init__(self, meter: Meter, name: str, account: Account, parent: Ctx | None = None):
        self._meter, self._parent, self._closed = meter, parent, False
        self.view, self.settings = meter.view, meter.settings
        self.name = meter.name(name)
        self.rng = random.Random(f"{meter.spec.seed}/{name}")
        self.account = account
        self.children: list[Ctx] = []
        self.refusals = 0
        self.answer: Files = {}                                # last proposed answer
        self.last_whole: Check | None = None                   # last visible check of WHOLE in this ctx
        self.passed: set[tuple[str, str]] = set()              # (piece, text) called ok by a check here or below

    @property
    def closed(self) -> bool:
        """True here or in any ctx above: ask() and check() raise Enough."""
        return self._closed or (self._parent is not None and self._parent.closed)

    @closed.setter
    def closed(self, value: bool) -> None:
        self._closed = value

    def agent(self, name: str, role: str, model: str) -> Agent:
        if model not in self._meter.prices.models:
            raise ValueError(f"no price for the model {model}")
        return Agent(self, self._meter.name(f"{self.name}/{name}"), role, model)

    def child(self, name: str, cap: Money | None = None) -> Ctx:
        """`cap` is a ceiling inside this ctx's own cap, not a transfer. None = the same cap."""
        c = Ctx(self._meter, f"{self.name}/{name}", Account(self.account.cap if cap is None else cap, self.account), self)
        self.children.append(c)
        return c

    async def check(self, goal: str, files: Files, by: Agent) -> Check:
        """Visible level only."""
        m = self._meter
        if goal != WHOLE and (self.view.reveal != "given" or goal not in {g.name for g in self.view.goals}):
            raise ValueError(f"{goal} cannot be checked by name")
        files = texts(files)
        self._open()
        async with Slot(m) as slot:
            hold = m.check_rate * round(m.check_limit_s * 10**6) // 10**6
            while True:
                self._open()
                if hold <= self.account.left():
                    break
                await self._money_back(by, hold)
            self.account.hold(hold)
            m.checks += 1
            return await slot.carry(self._check(goal, files, by, hold))

    async def _check(self, goal: str, files: Files, by: Agent, hold: Money) -> Check:
        m, cost = self._meter, 0
        try:
            c, cost, t = await m.look(goal, files, "visible", by.name, hold)
        finally:
            self.account.settle(hold, cost)
        good = [n for n in files if c.pieces.get(n) == "ok"] if goal == WHOLE else [goal] if c.ok else []
        for n in good:
            m.passed.setdefault((n, files[n]), {"by": by.name, "t": t, "matched": c.matched.get(n)})
            ctx: Ctx | None = self
            while ctx:
                ctx.passed.add((n, files[n]))
                ctx = ctx._parent
        # `matched` would tell which hidden steps were found; `pieces` is copied, as later runs get the same verdict
        c = replace(c, matched={}, pieces=dict(c.pieces))
        if goal == WHOLE:
            self.last_whole = c
        return c

    def propose(self, files: Files) -> None:
        self.answer = texts(files)
        self._meter.write("propose", ctx=self.name, pieces={n: self._meter.text(t) for n, t in files.items()})

    def note(self, kind: str, **data) -> None:
        self._meter.write("note", by=self.name, kind=kind, data=data)       # our own notes have no `by`

    def _open(self) -> None:
        """May work start now?"""
        m = self._meter
        if m.fault:
            raise HarnessFault(m.fault)
        if self.closed:
            raise self._refuse(Enough("closed"))
        if m.now() >= m.settings.wall_limit_s:
            m.stop = "time"
            raise self._refuse(OutOfTime(f"past {m.settings.wall_limit_s} s"))

    async def _money_back(self, by: Agent, needed: Money) -> None:
        """Waits for money that is only on hold. Refuses if there is none."""
        if self.account.tightest().held:
            await self.account.changed.wait()
            return
        m = self._meter
        m.stop, m.unspent = "money", self.account.left()
        m.write("refused", agent=by.name, why="money", left=m.unspent, needed=needed)
        raise self._refuse(OverBudget(f"{m.unspent} left, {needed} needed"))

    def _refuse(self, error: Stopped) -> Stopped:
        self.refusals += 1
        self._meter.refusals += 1
        if self.refusals > MAX_REFUSALS or self._meter.refusals > MAX_REFUSALS_IN_RUN:
            raise RunawaySetup(f"{self._meter.refusals} refused calls, {self.refusals} of them in {self.name}")
        return error


class Agent:
    def __init__(self, ctx: Ctx, name: str, role: str, model: str):
        self._ctx = ctx
        self.name, self.role, self.model = name, role, model
        self.messages: list[Message] = []

    async def ask(self, text: str, kind: str) -> Reply:
        """Adds both sides to `messages`. A refused or failed call adds nothing."""
        m = self._ctx._meter
        if type(text) is not str or kind not in ("plan", "solve", "pick"):
            raise TypeError(f"not a question: {text!r:.99}, {kind!r}")
        self._ctx._open()
        async with Slot(m) as slot:                            # slot first, then money
            for _ in range(ATTEMPTS):
                reply = await slot.carry(self._call(*await self._admit(text, kind)))
                if reply.stop != "error":
                    break
            else:
                raise m.fail(f"provider error: {reply.text}")
        self.messages += [Message("user", text), Message("assistant", reply.text)]
        return reply

    def forget(self) -> None:
        self.messages = []

    async def _admit(self, text: str, kind: str) -> tuple[Request, int, Money]:
        """Waits for the money. Returns the request, the most input it can have, and what is now on hold for it."""
        ctx, m, s, prices = self._ctx, self._ctx._meter, self._ctx.settings, self._ctx._meter.prices
        account = ctx.account
        r = Request(self.model, (*self.messages, Message("user", text)), s.max_output, self.name, kind, 0)
        try:
            bound = m.client.max_input_tokens(r)
            if type(bound) is not int or bound < 0:
                raise TypeError(f"the client counted {bound!r:.99} tokens")
        except Exception as e:
            raise m.broke(e)
        most = min(s.max_output, prices.context[self.model] - bound)
        if most < s.min_output:
            m.stop = "length"
            m.write("refused", agent=self.name, why="length", tokens=bound, context=prices.context[self.model])
            raise ctx._refuse(TooLong(f"{bound} tokens to read"))
        while True:
            ctx._open()
            out = min(most, prices.output_that_fits(self.model, bound, account.left()))
            if out >= most or (out >= s.min_output and not account.tightest().held):
                break
            await ctx._money_back(self, prices.worst(self.model, bound, s.min_output))
        hold = prices.worst(self.model, bound, out)
        account.hold(hold)                                     # no await between the test and the hold
        m.calls += 1
        ctx.refusals = 0                                       # it does not only ask in vain
        return replace(r, max_output=out, number=m.calls), bound, hold

    async def _call(self, r: Request, bound: int, hold: Money) -> Reply:
        """One billed attempt."""
        m, prices, out, odd = self._ctx._meter, self._ctx._meter.prices, r.max_output, None
        t0, start = m.now(), m.loop.time()
        try:
            reply = await m.client.complete(r)
            if not sound(reply):
                odd = TypeError(f"the client answered {reply!r:.200}")
                raise odd
            rest = reply.latency_s - (m.loop.time() - start)
            if m.virtual and rest > 1e-9:                      # a simulated client need not wait itself
                await asyncio.sleep(rest)
        except (Exception, asyncio.CancelledError) as e:       # the attempt may have been billed all the same
            reply = Reply(f"{type(e).__name__}: {e}", None, 0.0, "error")
        t1, u = m.now(), reply.usage
        whole = u is not None and all(type(v) is int and v >= 0 for v in astuple(u))
        read = whole and u.fresh_in + u.cache_write + u.cache_read
        breach = u is not None and not (whole and read <= bound and u.output <= out)
        if whole and reply.stop != "error":                    # nothing is read or said for nothing
            breach = breach or not read or bool(reply.text) and not u.output
        cost = prices.cost(self.model, u) if whole else hold   # not known, or not a number of tokens
        self._ctx.account.settle(hold, cost)
        if whole:
            m.usage = Usage(*map(sum, zip(astuple(m.usage), astuple(u))))
        columns = dict(zip(("fresh_in", "cache_write", "cache_read", "output"), astuple(u or Usage(0, 0, 0, 0))))
        m.write("call", call=r.number, agent=self.name, role=self.role, model=self.model, kind=r.kind, **columns,
                cost=cost, hold=hold, max_input=bound, max_output=out, t0=t0, t1=t1, stop=reply.stop,
                estimated=not whole, turn=len(r.messages), prompt_sha=m.text(r.messages[-1].text),
                reply_sha=m.text(reply.text))
        if odd:
            raise m.broke(odd)
        if breach:
            raise m.fail(f"meter breach: {self.name} reported {astuple(u)} for at most {bound} in, {out} out")
        return reply


def passes(ctx: Ctx) -> bool:
    """Did the answer of this ctx pass its last visible check, here or in the ctx below that it was taken from?"""
    return bool(ctx.answer) and (ctx.last_whole is not None and ctx.last_whole.ok
                                 or any(c.answer == ctx.answer and passes(c) for c in ctx.children))


async def together(*coros) -> list:
    """Waits for ALL. A Stopped comes back in place of its result; any other error is raised once all are done."""
    results = await asyncio.gather(*coros, return_exceptions=True)
    for r in results:
        if isinstance(r, BaseException) and not isinstance(r, Stopped):
            raise r
    return results
