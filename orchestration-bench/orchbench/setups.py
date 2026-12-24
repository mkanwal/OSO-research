"""The ways of organising agents that are compared. A setup asks agents for text and proposes an answer."""
import asyncio
import re
from dataclasses import dataclass, is_dataclass, replace
from fractions import Fraction
from graphlib import CycleError, TopologicalSorter

from orchbench import prompts
from orchbench.config import need, strict
from orchbench.ctx import Agent, Ctx, OverBudget, Stopped, TooLong, passes, together
from orchbench.types import WHOLE, Files, Goal, Setup, View


COMMENTS = {"code": r'''""".*?"""|\'{3}.*?\'{3}|#[^\n]*''', "lean": r"/-.*?-/|--[^\n]*"}


def rests_on(name: str, files: Files, domain: str) -> set[str]:
    """`name`, and every piece that its text mentions outside comments, or theirs."""
    found, todo = {name}, [name]
    while todo:
        text = re.sub(COMMENTS.get(domain, "(?!)"), " ", files.get(todo.pop(), ""), flags=re.S)
        new = set(re.findall(r"\w+", text)) & files.keys() - found
        found |= new
        todo += new
    return found


async def evaluate(ctx: Ctx, agent: Agent, files: Files, status: dict[str, str], changed: Files,
                   whole: bool) -> tuple[dict[str, str], bool, str]:
    """Checks the `changed` pieces and puts them into `files`. A piece whose status is `ok` is replaced only by
    another `ok` one. `status`: piece -> status before this change. Returns the new one, whether the whole
    answer passes, and the report text. With the steps not given and `whole` asked for, a wrong piece that a good
    target does not rest on is taken out of `files`: a manager never merges such a piece, and an agent alone has
    no way to drop it."""
    status, said = dict(status), []

    def take(name: str, now: str) -> None:
        if status.get(name) == "ok" and now != "ok":
            said.append(f"The new {name} was not kept ({now}); the one before it stays.")
        else:
            files[name], status[name] = changed[name], now

    if ctx.view.reveal == "given":
        goals = [g.name for g in ctx.view.goals]
        for name, text in changed.items():
            if name not in goals:
                said.append(f"{name} was dropped: no piece of that name is asked for.")
                continue
            c = await ctx.check(name, {**files, name: text}, agent)
            take(name, "ok" if c.ok else c.why)
            said += [f"{name}: {c.feedback}"] if c.feedback else []
        if not whole or any(status.get(g) != "ok" for g in goals):
            return status, False, prompts.report(status, "\n".join(said))
        c = await ctx.check(WHOLE, files, agent)
        status |= c.pieces
    else:
        c = await ctx.check(WHOLE, {**files, **changed}, agent)
        if c.ok:                             # keep exactly what passed
            files |= changed
        else:
            for name in changed:
                take(name, c.pieces.get(name, c.why))
        if not said:                         # what was checked is what we hold, so every status is news
            status |= c.pieces
        stray = [n for n in files if status[n] != "ok"]
        sound = all(status.get(n) == "ok" for n in rests_on("target", files, ctx.view.domain))
        if whole and not c.ok and sound and (stray or said):       # otherwise `files` is what was just checked
            for n in stray:
                said.append(f"{n} was taken out ({status.pop(n)}): nothing in the target rests on it.")
                del files[n]
            c = await ctx.check(WHOLE, files, agent)
            status |= c.pieces
    said += [f"The whole answer: {c.why}.", *([c.feedback] if c.feedback else [])]
    return status, c.ok, prompts.report(status, "\n".join(said))


async def work(ctx: Ctx, agent: Agent, goals: tuple[Goal, ...], files: Files, *, whole: bool, tries: int | None,
               fresh_after: int | None) -> bool:
    """The one shared loop: ask, read pieces, check, report back. Updates `files` in place; the pieces it is
    handed count as `ok`. Ends when the whole answer passes (`whole`) or every goal's piece is `ok`."""
    status = dict.fromkeys(files, "ok")

    def done() -> bool:                      # a check may call a piece `ok` that rests on a wrong one
        names = [n for g in goals
                 for n in ([g.name] if ctx.view.reveal == "given" else rests_on(g.name, files, ctx.view.domain))]
        return all(status.get(n) == "ok" for n in names)

    report, aside, tried, failed = "", "", 0, 0
    while tries is None or tried < tries:
        told = "\n\n".join(filter(None, (report, aside)))
        text = (prompts.next_message(told, "solve") if agent.messages
                else prompts.first_message(ctx.view, goals, files, told, "solve"))
        try:
            reply = await agent.ask(text, "solve")
        except (OverBudget, TooLong):
            if not agent.messages:
                raise
            agent.forget()                   # a long conversation is held at far more than it costs
            continue
        tried += 1
        changed, before = prompts.pieces(reply.text), status
        if changed:
            try:
                status, passed, report = await evaluate(ctx, agent, files, status, changed, whole)
            except Stopped:                  # no more checks: a piece that nobody could check is better than none
                asked = changed.keys() & {g.name for g in ctx.view.goals} if ctx.view.reveal == "given" else changed
                left = {n: changed[n] for n in changed if n in asked and status.get(n) != "ok"}
                files |= left
                if left:
                    ctx.propose(files)
                raise
            finally:
                if whole and files != ctx.answer:
                    ctx.propose(files)
            aside = ""
            if passed or not whole and done():
                return True
        else:
            report = report or prompts.report(status)
            aside = "Your last reply held no complete piece, so nothing changed."
        gained = any(s == "ok" and before.get(n) != "ok" for n, s in status.items())
        failed = 0 if gained else failed + 1
        if failed == fresh_after:
            agent.forget()
            failed = 0
    return False


@dataclass
class Single:
    model: str
    fresh_after: int | None                  # clear memory after this many failed tries in a row

    async def run(self, ctx: Ctx) -> None:
        agent = ctx.agent("solver", "solver", self.model)
        await work(ctx, agent, ctx.view.goals, {}, whole=True, tries=None, fresh_after=self.fresh_after)


def read_plan(text: str, view: View) -> dict[str, Goal]:
    """The items of a plan; `deps` are the items each one waits for. Raises ValueError, worded for the boss."""
    known = {g.name: g for g in view.goals}
    items = {}
    for b in prompts.blocks(text):
        if b.kind != "assign" or not prompts.NAME.match(b.name):
            continue
        if view.reveal == "given":           # ancestors are assumed, so nothing waits
            if b.name in known:
                items[b.name] = known[b.name]
        elif b.body.strip():
            items[b.name] = Goal(b.name, b.body, b.after)
    if not items:
        raise ValueError("Your plan had no usable item.")
    if view.reveal != "given":
        items = {n: replace(g, deps=tuple(a for a in g.deps if a in items)) for n, g in items.items()}
        try:
            TopologicalSorter({n: g.deps for n, g in items.items()}).prepare()
        except CycleError as e:
            raise ValueError(f"In your plan these items wait for each other: {', '.join(e.args[1])}.") from None
    return items


@dataclass
class Manager:
    manager_model: str
    worker_model: str
    tries: int                               # per worker
    fresh_after: int | None

    async def run(self, ctx: Ctx) -> None:
        files, status, unchecked = {}, {}, {}
        try:
            await self.rounds(ctx, files, status, unchecked)
        except Stopped:
            left = {n: t for n, t in unchecked.items() if status.get(n) != "ok"}
            if left:                         # only where there is nothing better
                ctx.propose({**files, **left})
            raise

    async def rounds(self, ctx: Ctx, files: Files, status: dict[str, str], unchecked: Files) -> None:
        """Until the whole passes. Updates all three in place; `unchecked`: what workers made when no check was left."""
        boss = ctx.agent("boss", "manager", self.manager_model)
        report, aside, number = "", "", 0
        while True:
            number += 1
            boss.forget()                    # each round it sees all pieces afresh
            told = "\n\n".join(filter(None, (report, aside)))
            reply = await boss.ask(prompts.first_message(ctx.view, ctx.view.goals, files, told, "plan"), "plan")
            try:
                items = read_plan(reply.text, ctx.view)
            except ValueError as e:
                aside = str(e)
                continue
            good = {n: t for n, t in files.items() if status[n] == "ok"}
            new, aside = await self.round(ctx, number, items, good, unchecked)
            if not new:
                continue
            files |= new
            status |= dict.fromkeys(new, "ok")
            ctx.propose(files)
            try:
                now, passed, report = await evaluate(ctx, boss, files, status, {}, whole=True)
                status.clear()
                status |= now
            finally:
                if files != ctx.answer:
                    ctx.propose(files)
            if passed:
                return

    async def round(self, ctx: Ctx, number: int, items: dict[str, Goal], good: Files,
                    unchecked: Files) -> tuple[Files, str]:
        """One worker per item, in parallel where the plan allows. Returns the new good pieces, and what the boss
        must hear of the items that are not finished. Adds to `unchecked`."""
        done = {n: asyncio.get_running_loop().create_future() for n in items}
        desks = asyncio.Semaphore(ctx.settings.max_parallel)
        new: Files = {}
        clashes: list[str] = []
        refused = False

        def merge(item: Goal, sub: Ctx, before: Files, made: Files) -> bool:
            """Side by side, two workers can give one name to different pieces. The first to come in stays, and the
            other item is not finished; but a set of pieces that solved the whole goes in as it is."""
            now, solved = {**good, **new}, sub.last_whole is not None and sub.last_whole.ok
            taken = [] if solved or ctx.view.reveal == "given" else [
                n for n, t in made.items() if now.get(n) not in (before.get(n), t)]
            new.update({n: t for n, t in made.items() if n not in taken})
            clashes.extend(f"{item.name} came with its own {n}, but another item had made a different {n} by then, "
                           f"which stays. Have helper pieces named after their item." for n in taken)
            return not taken

        async def one(item: Goal) -> None:
            nonlocal refused
            ok = False
            try:
                waits = () if ctx.view.reveal == "given" else item.deps
                if not all([await done[a] for a in waits]):
                    return
                async with desks:
                    if refused:              # no money or time: don't send forty more workers to hear the same
                        return
                    sub = ctx.child(f"r{number}-{item.name}")
                    before = {**good, **new}
                    start = {n: t for n, t in before.items() if n != item.name}
                    files = dict(start)
                    try:
                        ok = await work(sub, sub.agent("worker", "worker", self.worker_model), (item,), files,
                                        whole=False, tries=self.tries, fresh_after=self.fresh_after)
                    except Stopped:
                        refused = True
                        unchecked.update({n: t for n, t in sub.answer.items() if start.get(n) != t})
                        raise
                    finally:
                        right = {n for n, t in files.items() if start.get(n) == t or (n, t) in sub.passed}
                        made = {n: files[n] for n in files if start.get(n) != files[n] and n in right
                                and (ctx.view.reveal == "given" or rests_on(n, files, ctx.view.domain) <= right)}
                        ok = merge(item, sub, before, made) and ok
            finally:
                done[item.name].set_result(ok)

        await together(*map(one, items.values()))
        undone = [n for n, f in done.items() if not f.result()]
        return new, "\n".join([f"Items not finished: {', '.join(undone)}.", *clashes]) if undone else ""


@dataclass
class BestOf:
    k: int
    inner: dict
    pick_model: str
    pick_reserve: str                        # share of the money kept for the pick
    stop_at_first: bool

    def __post_init__(self):
        make_setup(self.inner)
        need(self.k >= 1 and 0 <= Fraction(self.pick_reserve) < 1, "best_of: bad k or pick_reserve")

    async def run(self, ctx: Ctx) -> None:
        cap = int(ctx.account.cap * (1 - Fraction(self.pick_reserve)) // self.k)
        tries = [ctx.child(f"try{i + 1}", cap) for i in range(self.k)]

        async def one(sub: Ctx) -> None:
            await make_setup(self.inner).run(sub)
            if self.stop_at_first and passes(sub):
                for other in tries:
                    if other is not sub:
                        other.closed = True

        await together(*map(one, tries))
        found = [t for t in tries if passes(t)]
        if not found:                        # nobody passed: the most `ok` pieces, then the most pieces
            ctx.propose(max(tries, key=lambda t: (len(t.passed & set(t.answer.items())), len(t.answer))).answer)
            return
        answers = [t.answer for i, t in enumerate(found) if t.answer not in [u.answer for u in found[:i]]]
        ctx.propose(answers[0])
        if len(answers) > 1:
            try:
                ctx.propose(answers[await self.pick(ctx, answers)])
            except Stopped:
                pass                         # the first one stands

    async def pick(self, ctx: Ctx, answers: list[Files]) -> int:
        """One paid call that sees all answers. A choice block shows each piece under a line `--- NAME ---`."""
        choices = [prompts.put("choice", str(i + 1), "\n\n".join(f"--- {n} ---\n{t}" for n, t in a.items()))
                   for i, a in enumerate(answers)]
        text = prompts.first_message(ctx.view, ctx.view.goals, {}, "\n\n".join(choices), "pick")
        reply = await ctx.agent("picker", "picker", self.pick_model).ask(text, "pick")
        names = [b.name for b in prompts.blocks(reply.text) if b.kind == "pick"]
        return int(names[0]) - 1 if names and names[0] in map(str, range(1, len(answers) + 1)) else 0


SETUPS: dict[str, type] = {"single": Single, "manager": Manager, "best_of": BestOf}


def make_setup(args: dict) -> Setup:
    """{"kind": "single", "model": ...} -> the setup. Unknown, missing or mistyped keys raise."""
    kind = SETUPS.get(args.get("kind"))
    need(kind is not None, f"no setup of kind {args.get('kind')!r}")
    rest = {k: v for k, v in args.items() if k != "kind"}
    setup = strict(kind, rest, args["kind"]) if is_dataclass(kind) else kind(**rest)
    for n in ("tries", "fresh_after"):
        need(rest.get(n) is None or rest[n] >= 1, f"{args['kind']}: {n} must be at least 1")
    return setup
