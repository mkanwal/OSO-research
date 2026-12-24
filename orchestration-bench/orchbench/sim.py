"""Simulated agents of known ability. They read the prompts a real model would get, and nothing else."""
import asyncio
import json
import math
import random
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from orchbench.prompts import blocks, put, read_report
from orchbench.types import Files, Message, Node, Reply, Request, Task, Usage

# A conversation repeats its earlier messages in every call.
read_blocks = lru_cache(maxsize=4096)(blocks)
read_marks = lru_cache(maxsize=4096)(read_report)


@dataclass(frozen=True)
class Profile:
    skill: float               # P(step right) = sigmoid(skill - hardness - drag*growth)
    drag: float                # skill lost per doubling of the conversation beyond 4,000 tokens
    stuck: float               # chance, per conversation and step, that it never gets this step
    blind: float               # the same, shared by every agent of this model on this task
    slip: float                # share of wrong pieces that pass the visible check
    locate: float              # chance of finding a wrong step when the whole fails and no piece is marked
    plan: float                # chance of a good plan
    pick: float                # chance of choosing a right answer when one is offered
    out_tokens: int            # median of the drawn reply length
    out_spread: float          # its log-spread
    tokens_per_s: float


def load_profiles(path: str | Path) -> dict[str, Profile]:
    return {model: Profile(**row) for model, row in json.loads(Path(path).read_text()).items()}


def tokens(text: str) -> int:
    return (len(text) + 3) // 4


def same(a: str, b: str) -> bool:
    return a.strip() == b.strip()


def holds(answer: str, text: str) -> bool:
    """Does `answer` show all lines of `text`, one after the other, however far they are indented?"""
    a, t = ("\n".join(line.strip() for line in x.strip().split("\n")) for x in (answer, text))
    return f"\n{t}\n" in f"\n{a}\n"


class Seen:
    """What a conversation says about the state of play."""

    def __init__(self, messages: tuple[Message, ...]):
        self.goals: dict[str, str] = {}             # name -> statement
        self.waits: set[str] = set()                # goals shown with what they build on
        self.pieces: Files = {}                     # the last text shown or sent
        self.marks: dict[str, str] = {}             # piece -> its status in the last report naming it
        self.choices: dict[str, str] = {}
        for b in (b for m in messages for b in read_blocks(m.text)):
            if b.kind == "report":
                self.marks |= read_marks(b.body)
            elif b.kind in ("goal", "piece", "choice"):
                {"goal": self.goals, "piece": self.pieces, "choice": self.choices}[b.kind][b.name] = b.body
                if b.kind == "goal" and b.after:
                    self.waits.add(b.name)

    def missing(self, step: str) -> bool:
        mark = self.marks.get(step, "")
        return mark.startswith("missing") or (step not in self.pieces and not mark)

    def marked_wrong(self, step: str) -> bool:
        return not self.missing(step) and self.marks.get(step, "ok") != "ok"


class SimClient:
    """A ModelClient. It holds the task's answers, but learns the state of play only from the prompt."""

    def __init__(self, task: Task, profiles: dict[str, Profile], seed: int):
        self.task, self.profiles, self.seed = task, profiles, seed
        self.nodes = {n.name: n for n in task.nodes}
        self.opened: Counter[str] = Counter()       # agent -> conversations begun

    def max_input_tokens(self, r: Request) -> int:
        return sum(tokens(m.text) for m in r.messages)

    async def complete(self, r: Request) -> Reply:
        who = self.profiles[r.model]
        call = sum(m.role == "assistant" for m in r.messages)
        self.opened[r.agent] += call == 0
        talk = f"{self.seed}/{r.agent}/{self.opened[r.agent]}"

        def draw(purpose: str) -> random.Random:
            return random.Random(f"{talk}/{call}/{purpose}")

        seen, size = Seen(r.messages), self.max_input_tokens(r)
        if r.kind == "solve":
            text = self.solve(r.model, size, seen, talk, draw)
        elif r.kind == "plan":
            text = self.plan(who, seen, draw)
        else:
            text = self.pick(who, seen, draw)

        length = who.out_tokens * math.exp(who.out_spread * draw("length").gauss(0, 1))
        output, stop = max(tokens(text), round(length)), "end"
        if output > r.max_output:                   # cut: the last block is never complete
            text, output, stop = text[:len(text) * r.max_output // output], r.max_output, "length"
        new = tokens(r.messages[-1].text) if call else size
        usage = Usage(0, new, size - new, output)
        seconds = output / who.tokens_per_s
        await asyncio.sleep(seconds)
        return Reply(text, usage, seconds, stop)

    def in_play(self, seen: Seen) -> list[str]:
        """The steps this agent works on. The target alone, with nothing said about what it builds on, means all
        of them. Any other goal is one step: what it builds on is at hand or, if the steps are given, assumed."""
        if "target" in seen.goals and "target" not in seen.waits:
            return list(self.nodes)
        return [n.name for n in self.task.nodes if any(same(n.statement, g) for g in seen.goals.values())]

    def solve(self, model: str, size: int, seen: Seen, talk: str, draw) -> str:
        who, steps = self.profiles[model], self.in_play(seen)
        if not steps:
            return "I do not know this goal."
        # nodes come in dependency order, so the first missing step has all it builds on
        todo = [s for s in steps if seen.marked_wrong(s)] or [s for s in steps if seen.missing(s)]
        step = todo[0] if todo else self.redo(who, seen, steps, draw)
        growth = math.log2(max(1, size / 4000))
        chance = 1 / (1 + math.exp(self.task.knobs.hardness + who.drag * growth - who.skill))
        never = (random.Random(f"{talk}/{step}/stuck").random() < who.stuck
                 or random.Random(f"{self.task.id}/{model}/{step}/blind").random() < who.blind)
        right = not never and draw("right").random() < chance
        return put("piece", step, self.task.reference[step] if right else self.wrong(who, step, draw))

    def wrong(self, who: Profile, step: str, draw) -> str:
        slips = [b.text for b in self.task.broken if b.node == step and b.passes_visible]
        plain = [b.text for b in self.task.broken if b.node == step and not b.passes_visible]
        slip = draw("slip").random() < who.slip
        return draw("wrong").choice(slips if slips and (slip or not plain) else plain)

    def redo(self, who: Profile, seen: Seen, steps: list[str], draw) -> str:
        """The whole failed, nothing is missing, nothing is marked. The one place where the answers are used."""
        bad = [s for s in steps if s in seen.pieces and not same(seen.pieces[s], self.task.reference[s])]
        return draw("redo").choice(bad if bad and draw("locate").random() < who.locate else steps)

    def plan(self, who: Profile, seen: Seen, draw) -> str:
        if draw("plan").random() >= who.plan:
            return put("assign", "target", seen.goals.get("target", self.nodes["target"].statement))
        steps = [s for s in self.nodes if seen.missing(s) or seen.marked_wrong(s)]
        items: list[Node] = [self.nodes[s] for s in steps or [self.redo(who, seen, list(self.nodes), draw)]]
        return "\n".join(put("assign", n.name, n.statement, n.deps) for n in items)

    def pick(self, who: Profile, seen: Seen, draw) -> str:
        right = [c for c, body in seen.choices.items() if all(holds(body, t) for t in self.task.reference.values())]
        wrong = [c for c in seen.choices if c not in right]
        good = right and (not wrong or draw("pick").random() < who.pick)
        return put("pick", draw("which").choice((right if good else wrong) or ["1"]))
