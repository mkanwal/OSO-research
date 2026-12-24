"""The meter: slots, money, time and faults."""
import asyncio

import pytest
from toy_run import BEST, MANAGER, SHEET, SINGLE, Client, of, run, task

from orchbench import store
from orchbench.audit import audit_run
from orchbench.ctx import Enough, OutOfTime, OverBudget, Stopped, together
from orchbench.money import dollars
from orchbench.setups import SETUPS
from orchbench.toy import Script, ToyDomain
from orchbench.types import WHOLE, Reply, Usage


@pytest.fixture
def plug(monkeypatch):
    """Runs a plain async function as a setup."""
    def go(body, t=None, client=None, **more):
        class Plug:
            async def run(self, ctx):
                await body(ctx)
        monkeypatch.setitem(SETUPS, "plug", Plug)
        t = t or task()
        return run({"kind": "plug"}, t, client or Client(lambda r, n: ""), **more)
    return go


def at_once(log):
    work = of(log, "call") + [c for c in of(log, "check") if c["level"] == "visible"]
    return max(sum(o["t0"] <= w["t0"] < o["t1"] for o in work) for w in work)


@pytest.mark.parametrize("setup", [MANAGER, {**BEST, "k": 7}])
@pytest.mark.parametrize("limit", [1, 4])
def test_at_most_max_parallel_calls_and_checks_overlap(tmp_path, setup, limit):
    t = task(13)
    r, log = run(setup, t, Script(t, 0.3, 2), budget="5", folder=tmp_path, max_parallel=limit, check_seconds=0.7)
    assert r.status == "finished" and at_once(log) == limit


def test_money_waits_while_a_hold_is_out(plug, tmp_path):
    """Two calls that each hold 0.025 and cost 0.0024, at a cap of 0.03: the second waits, and is not refused."""
    async def body(ctx):
        got = await together(*(ctx.agent(f"a{i}", "x", "sim-strong").ask("hi", "solve") for i in range(2)))
        assert all(isinstance(x, Reply) for x in got)
    r, log = plug(body, budget="0.03", folder=tmp_path)
    calls = of(log, "call")
    assert [c["hold"] for c in calls] == [dollars("0.025")] * 2 and not of(log, "refused")
    assert calls[1]["t0"] == calls[0]["t1"] and r.spent == 2 * dollars("0.0024")


def test_refused_when_no_money_can_come_back(plug, tmp_path):
    async def body(ctx):
        agent = ctx.agent("a", "x", "sim-strong")
        with pytest.raises(OverBudget):
            await agent.ask("hi", "solve")
        assert agent.messages == []
        await agent.ask("hi", "solve")
    r, log = plug(body, budget="0.0089", folder=tmp_path)         # input 0.005 and 200 tokens out 0.004 need 0.009
    assert r.stop == "money" and r.status == "failed" and r.unspent_refused == dollars("0.0089")
    assert of(log, "refused")[0] | {"n": 0, "t": 0} == {"n": 0, "t": 0, "e": "refused", "agent": "root/a", "why": "money",
                                                       "left": dollars("0.0089"), "needed": dollars("0.009")}


def test_a_call_may_cost_exactly_what_is_left_and_output_shrinks_to_fit(plug, tmp_path):
    say = Client(lambda r, n: Reply("", Usage(0, 1000, 0, r.max_output), 1.0))
    async def body(ctx):
        await ctx.agent("a", "x", "sim-strong").ask("hi", "solve")
    r, log = plug(body, client=say, budget="0.015", folder=tmp_path)
    assert of(log, "call")[0]["max_output"] == 500 and r.spent == dollars("0.015")


def test_a_race_for_the_last_cent_never_passes_the_cap(plug, tmp_path):
    say = Client(lambda r, n: Reply("", Usage(0, 1000, 0, r.max_output), 1.0))
    async def body(ctx):
        kids = [ctx.child(f"k{i}", ctx.account.cap * 2) for i in range(9)]     # a child cap above the parent's
        await together(*(k.agent("a", "x", "sim-strong").ask("hi", "solve") for k in kids))
    r, log = plug(body, client=say, budget="0.06", folder=tmp_path)
    assert dollars("0.05") < r.spent <= dollars("0.06") and len(of(log, "refused")) == 9 - len(of(log, "call"))
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []


def test_unknown_usage_charges_the_hold(plug, tmp_path):
    async def body(ctx):
        await ctx.agent("a", "x", "sim-strong").ask("hi", "solve")
    r, log = plug(body, client=Client(lambda r, n: Reply("", None, 1.0)), folder=tmp_path)
    call = of(log, "call")[0]
    assert call["estimated"] and call["cost"] == call["hold"] == r.spent == dollars("0.025")
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []


@pytest.mark.parametrize("usage", [Usage(-1, 0, 0, 5), Usage(1.5, 0, 0, 5), Usage(600, 0, 401, 5), Usage(0, 0, 0, 1001),
                                   Usage(True, 0, 0, 5)])
def test_a_meter_breach_is_void_even_if_the_setup_swallows_it(plug, tmp_path, usage):
    async def body(ctx):
        for name in "ab":
            try:
                await ctx.agent(name, "x", "sim-strong").ask("hi", "solve")
            except Exception:
                pass
    r, log = plug(body, client=Client(lambda r, n: Reply("", usage, 1.0)), folder=tmp_path)
    assert r.status == "void" and r.stop.startswith("meter breach") and len(of(log, "call")) == 1
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []


@pytest.mark.parametrize("usage,cost", [(None, "0.025"), (Usage(100, 0, 0, 0), "0.0004")])
def test_a_provider_error_is_tried_again_and_each_attempt_is_billed(plug, tmp_path, usage, cost):
    async def body(ctx):
        agent = ctx.agent("a", "x", "sim-strong")
        assert (await agent.ask("hi", "solve")).text == "fine" and len(agent.messages) == 2
    say = Client(lambda r, n: Reply("fine", Usage(0, 100, 0, 5), 1.0) if n == 2 else Reply("", usage, 1.0, "error"))
    r, log = plug(body, client=say, folder=tmp_path)
    assert r.stop == "gave_up" and [c["call"] for c in of(log, "call")] == [1, 2, 3]
    assert r.spent == 2 * dollars(cost) + dollars("0.0006")


@pytest.mark.parametrize("say", [lambda r, n: Reply("overloaded", None, 1.0, "error"), lambda r, n: {}["overloaded"]])
def test_three_provider_errors_void_the_run(plug, tmp_path, say):
    async def body(ctx):
        await ctx.agent("a", "x", "sim-strong").ask("hi", "solve")
    r, log = plug(body, client=Client(say), folder=tmp_path)
    assert r.status == "void" and "overloaded" in r.stop and len(of(log, "call")) == 3
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []


class Faulty(ToyDomain):
    """Its checks break the first `times` times they are asked at `level`."""

    def __init__(self, level, times):
        super().__init__("toy")
        self.level, self.times = level, times

    def check(self, task, goal, files, level, reveal):
        if level == self.level and self.times:
            self.times -= 1
            raise RuntimeError("no box")
        return super().check(task, goal, files, level, reveal)


@pytest.mark.parametrize("level", ["visible", "final"])
def test_a_check_that_breaks_once_is_retried_twice_is_void(tmp_path, level):
    t = task()
    for times, status in [(1, "finished"), (2, "void")]:
        r, log = run(SINGLE, t, folder=tmp_path / str(times), domain=Faulty(level, times))
        assert r.status == status and sum(c["why"].startswith("fault") for c in of(log, "check")) == times
        assert audit_run(tmp_path / str(times) / "logs" / "run.jsonl", SHEET) == []
    assert r.stop.startswith("check broke")


def test_checks_are_billed_by_time_and_never_above_the_hold(plug, tmp_path):
    t = task()
    async def body(ctx):
        agent = ctx.agent("a", "x", "sim-strong")
        for _ in range(3):
            await ctx.check(WHOLE, {}, agent)
    for seconds, cost in [(0.25, "0.0075"), (5.0, "0.03")]:                 # the toy limit is 1 s
        r, log = plug(body, t, budget="0.05", folder=tmp_path / str(seconds), check_seconds=seconds,
                      check_usd_per_second="0.01")
        assert r.spent == dollars(cost) and audit_run(tmp_path / str(seconds) / "logs" / "run.jsonl", SHEET) == []
    r, log = plug(body, t, budget="0.025", check_seconds=1.0, check_usd_per_second="0.01")
    assert (r.stop, r.spent, r.unspent_refused) == ("money", dollars("0.02"), dollars("0.005"))


def test_no_call_or_check_starts_past_the_time_limit(plug, tmp_path):
    t = task()
    async def body(ctx):
        agent = ctx.agent("a", "x", "sim-strong")
        for _ in range(2):
            await agent.ask("hi", "solve")
        with pytest.raises(OutOfTime):
            await ctx.check(WHOLE, {}, agent)
        await agent.ask("hi", "solve")
    r, log = plug(body, t, Client(lambda r, n: "", seconds=6.0), wall_limit_s=10, folder=tmp_path)
    assert (r.stop, r.status, r.wall_s) == ("time", "failed", 12.0) and len(of(log, "call")) == 2


def test_a_setup_that_swallows_every_refusal_is_stopped(plug):
    async def body(ctx):
        agent = ctx.agent("a", "x", "sim-strong")
        while True:
            try:
                await agent.ask("hi", "solve")
            except Exception:
                pass
    r, _ = plug(body, budget="0.02")
    assert (r.status, r.stop) == ("failed", "setup_error") and r.spent <= dollars("0.02")


def test_a_runaway_that_opens_a_new_ctx_each_time_is_stopped_too(plug):
    async def body(ctx):
        for i in range(10**6):
            try:
                await ctx.child(f"k{i}").agent("a", "x", "sim-strong").ask("hi", "solve")
            except Exception:
                pass
    r, _ = plug(body, budget="0.001")
    assert (r.status, r.stop) == ("failed", "setup_error")


@pytest.mark.parametrize("swallow", [False, True])
@pytest.mark.parametrize("what", ["the token counter", "the disk"])
def test_a_fault_of_ours_outside_a_call_or_check_is_void_too(plug, tmp_path, monkeypatch, what, swallow):
    def broken(*_):
        raise OSError("down")
    client = Client(lambda r, n: "", bound=broken if what == "the token counter" else lambda r: 1000)
    async def body(ctx):
        if what == "the disk":
            with monkeypatch.context() as patch:
                patch.setattr(store, "write_bytes", broken)
                await go(ctx)
        else:
            await go(ctx)
    async def go(ctx):
        try:
            await ctx.agent("a", "x", "sim-strong").ask("hi", "solve")
        except Exception:
            if not swallow:
                raise
    r, log = plug(body, client=client, folder=tmp_path)
    assert (r.status, r.stop) == ("void", "our side broke: OSError: down")
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []


def test_work_a_setup_forgets_is_waited_for_and_starts_nothing_new(plug, tmp_path):
    late = []
    async def talk(agent):
        for _ in range(3):
            late.append(await agent.ask("hi", "solve"))
    async def body(ctx):
        late.append(asyncio.create_task(talk(ctx.agent("a", "x", "sim-strong"))))
        await asyncio.sleep(1.5)
    r, log = plug(body, folder=tmp_path)
    assert len(of(log, "call")) == 2 and r.wall_s == 2.0
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []


def test_what_a_ctx_promises(plug):
    t = task()
    async def body(ctx):
        agent, kid = ctx.agent("a", "x", "sim-strong"), ctx.child("kid", 5)
        for again in (lambda: ctx.agent("a", "x", "sim-strong"), lambda: ctx.child("a"), lambda: ctx.child("kid")):
            with pytest.raises(ValueError, match="already used"):
                again()
        with pytest.raises(ValueError, match="no price"):
            ctx.agent("b", "x", "gpt")
        with pytest.raises(ValueError, match="by name"):
            await ctx.check("n01", t.reference, agent)                      # the steps are hidden
        c = await ctx.check(WHOLE, t.reference, agent)
        assert c.ok and c.matched == {} and ctx.last_whole == c and kid.last_whole is None
        deep = kid.child("deep")
        assert (deep.name, deep.account.cap, ctx.children) == ("root/kid/deep", 5, [kid])
        assert deep.rng.random() != kid.rng.random()
        ctx.closed = True
        assert deep.closed
        for stopped in (agent.ask("hi", "solve"), deep.check(WHOLE, {}, agent)):
            with pytest.raises(Enough):
                await stopped
        ctx.closed = False
        ctx.propose(t.reference)
    r, _ = plug(body, t)
    assert (r.status, r.stop, r.steps_standing) == ("finished", "done", 4)


def test_together_waits_for_all_before_it_raises(plug):
    ended = []
    async def one(kind, seconds):
        await asyncio.sleep(seconds)
        ended.append(seconds)
        if kind:
            raise kind("x")
        return seconds
    async def body(ctx):
        got = await together(one(OverBudget, 1), one(None, 2))
        assert isinstance(got[0], Stopped) and got[1] == 2
        with pytest.raises(KeyError):
            await together(one(KeyError, 1), one(None, 3))
        assert ended == [1, 2, 1, 3]
        ctx.note("reached")
        ctx.propose({"target": "x"})
    r, _ = plug(body)
    assert r.stop == "gave_up"


def test_real_time_runs_the_same_code(tmp_path):
    t = task(6)
    client = Script(t, 0.2, 1, seconds=0.0)
    r, log = run(MANAGER, t, client, folder=tmp_path, virtual=False)
    assert r.status == "finished" and 0 < r.wall_s < 20
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []
