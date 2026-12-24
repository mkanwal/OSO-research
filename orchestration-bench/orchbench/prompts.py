"""The plain-text protocol between setups and models. Setups write it, simulated models read it."""
import re
from dataclasses import dataclass

from orchbench.types import Files, Goal, View

HEAD = re.compile(r"^=== (goal|piece|report|assign|choice|pick)(?: (\w+))?(?: after ([\w,]+))? ===$")
END = "=== end ==="
NAME = re.compile(r"^[a-z]\w{0,30}$")            # what a piece may be called

ASK = {
    "solve": "ASK solve. Reply with one block per piece you add or replace: a line `=== piece NAME ===`, "
             "the text, a line `=== end ===`. The final result must be in the piece named `target`.",
    "plan": "ASK plan. Split the open work. Reply with one block per item: a line "
            "`=== assign NAME after A,B ===` (leave out `after` if it needs nothing), what must be done, "
            "stated in full, then a line `=== end ===`. The whole must end in a piece named `target`.",
    "pick": "ASK pick. Choose the answer most likely to be right. Reply with a line `=== pick N ===` "
            "and a line `=== end ===`.",
}


@dataclass(frozen=True)
class Block:
    kind: str
    name: str
    after: tuple[str, ...]
    body: str


def marker(line: str) -> bool:
    """Would `blocks` read this line as the start or end of a block?"""
    return line.rstrip() == END or bool(HEAD.match(line.rstrip()))


def put(kind: str, name: str = "", body: str = "", after: tuple[str, ...] = ()) -> str:
    head = f"=== {kind}" + (f" {name}" if name else "") + (f" after {','.join(after)}" if after else "") + " ==="
    if not HEAD.match(head) or any(map(marker, body.split("\n"))):
        raise ValueError(f"cannot write block {head!r}")
    return f"{head}\n{body}\n{END}"


def blocks(text: str) -> list[Block]:
    """Every complete block, in order. Text outside blocks and unfinished blocks are ignored."""
    out, head, body = [], None, []
    for line in text.split("\n"):
        m = HEAD.match(line.rstrip())
        if m:
            head, body = m, []
        elif head and line.rstrip() == END:
            out.append(Block(head[1], head[2] or "", tuple((head[3] or "").split(",")) if head[3] else (),
                             "\n".join(body)))
            head = None
        elif head:
            body.append(line)
    return out


def pieces(text: str) -> Files:
    return {b.name: b.body for b in blocks(text) if b.kind == "piece" and NAME.match(b.name)}


def report(status: dict[str, str], feedback: str = "") -> str:
    """One line per piece, `name: ok` or `name: what is wrong`, then a blank line and the full feedback.
    Feedback may quote anything, so a line in it that looks like a block marker is indented by one space."""
    lines = [f"{n}: {s.splitlines()[0] if s else '?'}" for n, s in status.items()]
    quoted = [" " + line if marker(line) else line for line in feedback.split("\n")]
    return put("report", "", "\n".join(lines) + "\n\n" + "\n".join(quoted))


def read_report(body: str) -> dict[str, str]:
    return dict(line.split(": ", 1) for line in body.split("\n\n", 1)[0].splitlines() if ": " in line)


def first_message(view: View, goals: tuple[Goal, ...], files: Files, last_report: str, ask: str) -> str:
    """Everything a fresh agent needs; also used after an agent's memory is cleared."""
    parts = [f"TASK {view.task_id}", view.text]
    parts += [put("goal", g.name, g.statement, g.deps) for g in goals]
    parts += [put("piece", n, t) for n, t in files.items()]
    return "\n\n".join([*parts, *([last_report] if last_report else []), ASK[ask]])


def next_message(last_report: str, ask: str) -> str:
    return f"{last_report}\n\n{ASK[ask]}"
