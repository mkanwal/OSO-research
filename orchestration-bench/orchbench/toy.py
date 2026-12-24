"""A domain without a sandbox, to test the harness and to feed the large simulated studies. The right piece for
a node is a fixed string. `toy` tells which piece is wrong; `toy-quiet` calls every piece that is there `ok` and
tells only whether the whole passes, as hidden code does. Also `Script`, the simplest model client."""
import hashlib
import random

from orchbench.graph import build_graph
from orchbench.prompts import blocks, put, read_report
from orchbench.types import (WHOLE, Broken, Check, Files, Goal, Knobs, Node, Reply, Request, Reveal, Task, Usage, View)


def word(*parts) -> str:
    return hashlib.sha256("/".join(map(str, parts)).encode()).hexdigest()[:20]


class ToyDomain:
    check_limit_s = 1.0

    def __init__(self, name: str = "toy"):
        self.name = name

    def make(self, knobs: Knobs, kind: str, seed: int, index: int) -> Task:
        rng = random.Random(seed)
        deps = build_graph(knobs, rng)
        names = [f"n{i + 1:02d}" for i in range(len(deps) - 1)] + ["target"]
        nodes, reference, broken = [], {}, []
        for name, ds in zip(names, deps):
            on = tuple(names[d] for d in ds)
            statement = (f"Write the one line that answers riddle {word(seed, name, 'riddle')}, worked out from "
                         f"{', '.join(on) or 'nothing else'}. It gives the name of this piece, then an equals sign, "
                         f"then the word the riddle stands for.")
            nodes.append(Node(name, on, statement, f"{name}, from {', '.join(on) or 'nothing'}"))
            reference[name] = f"{name} = {word(seed, name)}"
            broken.append(Broken(name, "wrong", f"{name} = {word(seed, name, 'wrong')}", False))
            broken.append(Broken(name, "looks-right", f"{name} = {word(seed, name, 'looks right')}", True))
        rules = [f"One line answers riddle {word(seed, n, 'rule')}." for n in names]
        rng.shuffle(rules)
        return Task(f"{self.name}-{kind}-{knobs.nodes:03d}-{index:04d}", self.name, kind, knobs.nodes, seed, knobs,
                    tuple(nodes), reference, tuple(broken), {"rules": rules}, {})

    def validate(self, task: Task) -> list[str]:
        wrong = [f"reference: {task.id}"] if not self.check(task, WHOLE, task.reference, "final", "hidden").ok else []
        for b in task.broken:
            files = {**task.reference, b.node: b.text}
            if self.check(task, WHOLE, files, "final", "hidden").ok:
                wrong.append(f"{b.node} {b.kind}: passes the final check")
            if self.check(task, WHOLE, files, "visible", "hidden").ok != b.passes_visible:
                wrong.append(f"{b.node} {b.kind}: wrong answer from the visible check")
        return wrong

    def view(self, task: Task, reveal: Reveal) -> View:
        shown = task.nodes if reveal == "given" else task.nodes[-1:]
        goals = tuple(Goal(n.name, n.statement, n.deps if reveal == "given" else ()) for n in shown)
        text = "Solve the riddles.\n" + "\n".join(task.shared["rules"])
        if reveal == "interfaces":
            text += "\nThe pieces:\n" + "\n".join(n.interface for n in task.nodes)
        return View(task.id, self.name, reveal, text, goals)

    def check(self, task: Task, goal: str, files: Files, level: str, reveal: Reveal) -> Check:
        right = {n: {t} for n, t in task.reference.items()}
        if level == "visible":
            for b in task.broken:
                if b.passes_visible:
                    right[b.node].add(b.text)
        if goal != WHOLE:
            why = "missing" if goal not in files else "ok" if files[goal] in right[goal] else "wrong"
            return Check(why == "ok", why, pieces={goal: why}, used=(goal,) if why == "ok" else ())
        status = {n: "ok" if t in right.get(n, ()) else "wrong" for n, t in files.items()}
        why = "missing" if right.keys() - files.keys() else "wrong" if "wrong" in status.values() else "ok"
        names = {t: n for n, t in task.reference.items()}
        matched = {n: names[t] for n, t in files.items() if t in names}
        if self.name == "toy-quiet":
            status = dict.fromkeys(files, "ok")
        return Check(why == "ok", why, "", status, tuple(right) if why == "ok" else (), matched)


class Script:
    """A model client that does every step right, or wrong with chance `miss`. For smoke tests: it knows the
    task's answers and reads from the prompt only which pieces are there and which are marked wrong."""

    def __init__(self, task: Task, miss: float, seed: int, tokens: int = 100, seconds: float = 1.0):
        self.task, self.miss, self.tokens, self.seconds = task, miss, tokens, seconds
        self.seed = seed
        self.asked: dict[str, int] = {}

    def max_input_tokens(self, r: Request) -> int:
        return sum(len(m.text) for m in r.messages)

    async def complete(self, r: Request) -> Reply:
        self.asked[r.agent] = self.asked.get(r.agent, 0) + 1
        rng = random.Random(f"{self.seed}/{r.agent}/{self.asked[r.agent]}")
        seen = [b for m in r.messages for b in blocks(m.text)]
        held = {b.name for b in seen if b.kind == "piece"}
        for b in seen:
            if b.kind == "report":
                marks = read_report(b.body)
                held = (held | marks.keys()) - {n for n, s in marks.items() if s != "ok"}
        goals = {b.name for b in seen if b.kind == "goal"}
        steps = [n for n in self.task.nodes if n.name in goals or "target" in goals]
        todo = [n for n in steps if n.name not in held] or steps
        if r.kind == "pick":
            text = put("pick", "1")
        elif r.kind == "plan":
            text = "\n".join(put("assign", n.name, n.statement, n.deps) for n in todo)
        else:
            wrong = next(b.text for b in self.task.broken if b.node == todo[0].name)
            text = put("piece", todo[0].name, wrong if rng.random() < self.miss else self.task.reference[todo[0].name])
        return Reply(text, Usage(0, sum(len(m.text) for m in r.messages) // 4, 0, min(self.tokens, r.max_output)),
                     self.seconds)
