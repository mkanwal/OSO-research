"""Every record that passes between parts of the benchmark. Data and protocols only."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Money = int                    # whole number of 1e-12 dollars
Files = dict[str, str]         # piece name -> its text, in the order the pieces must be joined
Reveal = Literal["given", "interfaces", "hidden"]
WHOLE = "*"                    # as the goal of a check: the complete answer, nothing assumed

# ---- tasks -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Knobs:
    nodes: int                 # checkable results, the target included
    depth: int                 # nodes on the longest chain
    width: int                 # most nodes side by side
    fan_in: int                # most nodes of the layer before that one node builds on
    coupling: int              # further dependencies per node, from anywhere earlier; 0 = a tree
    hardness: int              # size of one node; the same for every node of a ladder


@dataclass(frozen=True)
class Node:
    name: str                  # "n01", "n02", ...; the target is always called "target"
    deps: tuple[str, ...]
    statement: str             # what must be true of this node, in full
    interface: str             # what the `interfaces` view shows: name, form, dependencies


@dataclass(frozen=True)
class Broken:
    node: str
    kind: str                  # "drop-rule", "sorry", ...
    text: str                  # replaces the reference text of `node`
    passes_visible: bool       # True: only the final check catches it


@dataclass(frozen=True)
class Task:                    # holds the answers: never given to a setup, a prompt or the box
    id: str                    # "<domain>-<kind>-<steps:03d>-<index:04d>"
    domain: str                # "code" | "lean" | "toy"
    kind: str                  # ladder it belongs to: "loose" | "tight" | any other name
    steps: int                 # difficulty: steps in our reference solution (= number of nodes)
    seed: int
    knobs: Knobs
    nodes: tuple[Node, ...]    # dependency order, target last
    reference: Files
    broken: tuple[Broken, ...]
    shared: dict[str, Any]     # may be shown: text of each view, public examples, Lean definitions
    private: dict[str, Any]    # hidden inputs, expected outputs, build data


@dataclass(frozen=True)
class Goal:
    name: str
    statement: str
    deps: tuple[str, ...] = ()


@dataclass(frozen=True)
class View:                    # everything a setup may know about a task
    task_id: str
    domain: str
    reveal: Reveal
    text: str                  # complete statement of the task, ready for a prompt
    goals: tuple[Goal, ...]    # what can be checked by name: all nodes if given, else only "target"


@dataclass(frozen=True)
class Check:
    ok: bool                   # the goal asked about is met
    why: str                   # ok | missing | wrong | error | timeout | too_big | forbidden; may add ", <note>"
    feedback: str = ""         # full text for the agent; always "" from a final check
    pieces: dict[str, str] = field(default_factory=dict)   # piece -> "ok" or what is wrong with it
    used: tuple[str, ...] = ()                             # pieces the met goal really rests on
    matched: dict[str, str] = field(default_factory=dict)  # piece -> reference node it equals; log only
    seconds: float = 0.0


class HarnessFault(Exception):
    """Something of ours broke (box, checker, meter). The run is void, never a failure of the setup."""


class Domain(Protocol):
    name: str
    check_limit_s: float       # the most one check may be billed for; held when checks are billed

    def make(self, knobs: Knobs, kind: str, seed: int, index: int) -> Task: ...
    def validate(self, task: Task) -> list[str]: ...       # problems found; [] = accepted
    def view(self, task: Task, reveal: Reveal) -> View: ...

    def check(self, task: Task, goal: str, files: Files, level: Literal["visible", "final"],
              reveal: Reveal) -> Check: ...
    # goal = WHOLE: do these pieces together meet the target? `pieces` has a status for each.
    # goal = a node's name (reveal "given" only): is this node's piece right, its ancestors assumed?
    #     Only files[goal] is read. Every other entry is ignored, also when it is an ancestor.
    # "visible" is what a buyer could run; "final" is the only check that ranks.

# ---- model calls -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Usage:
    fresh_in: int
    cache_write: int
    cache_read: int
    output: int                # reasoning tokens included


@dataclass(frozen=True)
class Message:
    role: Literal["system", "user", "assistant"]
    text: str


@dataclass(frozen=True)
class Request:
    model: str
    messages: tuple[Message, ...]
    max_output: int
    agent: str                 # full name, e.g. "root/w1"
    kind: Literal["plan", "solve", "pick"]
    number: int                # 1, 2, ... over the run; for the log, depends on scheduling


@dataclass(frozen=True)
class Reply:
    text: str
    usage: Usage | None        # None: the provider did not say; the full hold is charged
    latency_s: float
    stop: Literal["end", "length", "error"] = "end"    # length: cut at max_output, charged in full


class ModelClient(Protocol):
    def max_input_tokens(self, r: Request) -> int: ...     # a true upper bound
    async def complete(self, r: Request) -> Reply: ...     # one billable attempt, no hidden retries

# ---- runs ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Settings:                # the same for every setup in an experiment
    reveal: Reveal
    max_parallel: int          # agents working at once
    min_output: int            # below this a call is not worth making
    max_output: int
    wall_limit_s: float
    check_seconds: float       # what one check takes in virtual time
    check_usd_per_second: str  # "0" = checks are free, but still logged


@dataclass(frozen=True)
class RunSpec:
    run_id: str                # "<setup>__<budget>__<task id>"
    setup: str                 # label from the experiment file
    setup_args: dict[str, Any]
    task_id: str
    budget_usd: str
    settings: Settings
    seed: int                  # config.seed_for(experiment seed, run_id)
    experiment: str = ""       # config.files_sha of the experiment file; "" outside an experiment


@dataclass(frozen=True)
class RunResult:               # one line of results.jsonl; scoring reads these and experiment.json
    run_id: str
    setup: str
    budget_usd: str
    domain: str
    kind: str
    reveal: Reveal
    steps: int
    task_id: str
    status: Literal["finished", "failed", "void"]
    stop: str                  # done | money | time | length | gave_up | setup_error | <fault text>
    ceiling: bool              # the answer of the root or of any ctx below it passes the final check
    spent: Money
    unspent_refused: Money     # money left when a call was last refused, else 0
    usage: Usage
    wall_s: float
    steps_standing: int        # reference steps matched in the last answer; explains stalls, never ranks


class Setup(Protocol):
    async def run(self, ctx: Any) -> None: ...             # ctx: orchbench.ctx.Ctx
