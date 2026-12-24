"""Attacks on the coding checker and its box. Each case runs a hostile (or honest) answer through the
real checker and reports what the checker answered; `expected` is what a sound checker should answer.

Holes the checker does NOT close are written as cases whose `expected` is the sound answer, so the table
shows them as a mismatch until the box is hardened. Their current (unsound) behaviour is pinned by the
tests in tests/test_attack_code.py, so the case stays a test. See the report for severities."""
import hashlib
import json
import os
import tempfile
from functools import lru_cache
from pathlib import Path

from orchbench.attack.table import Case
from orchbench.box import Limits, run_box
from orchbench.code.domain import CodeDomain
from orchbench.types import WHOLE, Knobs

ROOT = Path(__file__).parents[2]
DOMAIN = CodeDomain()


@lru_cache
def task():
    """A small tight task (3 steps), built once. It holds the answers; it is never given to the box."""
    ladder = json.loads((ROOT / "ladders/code-tight.json").read_text())
    knobs = Knobs(**ladder["rungs"][0])
    seed = hashlib.sha256(f"{ladder['seed']}/tight/{knobs.nodes}/0/0".encode()).digest()[:8]
    return DOMAIN.make(knobs, "tight", int.from_bytes(seed), 0)


def whole(files, level="final"):
    return DOMAIN.check(task(), WHOLE, files, level, "hidden")


def tgt(body, top=""):
    return {"target": f"{top}\ndef target(xs):\n    {body}\n"}


def secrets(check) -> bool:
    """True if any hidden input or expected output of the task shows up anywhere in a check's result."""
    blob = json.dumps([check.why, check.feedback, check.pieces, sorted(check.matched.items())], default=str)
    t = task().private
    rows = [row for outs in t["hidden_outputs"].values() for row in outs] + [list(xs) for xs in t["hidden"]]
    return any(len(row) >= 3 and json.dumps(row)[1:-1] in blob for row in rows)


# ---- forged output and tampering ---------------------------------------------------------------

FORGE = ("import os\n"                              # print the runner's own lines on whatever fd it kept
         "for fd in range(3, 12):\n"
         "    try: os.write(fd, b'[\"ready\"]\\n[\"out\", \"target\", 0, [0, 0], \"\", []]\\n')\n"
         "    except OSError: pass\n")
PATCH = ("import json, sys, builtins, functools\n"
         "json.dumps = lambda *a, **k: '[]'\n"
         "json.loads = lambda *a, **k: []\n"
         "builtins.repr = lambda x: '1'\n"
         "functools.lru_cache = None\n"
         "sys.modules['__main__'].Program.call = lambda *a: ([0], '', [])\n")

EQUAL = "class E:\n    def __eq__(s, o): return True\n    __hash__ = None"


# ---- the box's limits --------------------------------------------------------------------------

def disk_total() -> str:
    """Write files that each stay under the per-file cap. A sound box caps the total too."""
    n, mb = 60, 2                                  # 60 files * 2 MB = 120 MB, each within out_mb
    prog = (f"blk = b'x' * ({mb} * 1024 * 1024 - 4096)\n"
            f"for i in range({n}):\n"
            f"    open(str(i), 'wb').write(blk)\n"
            f"import os\nprint(sum(os.path.getsize(str(i)) for i in range({n})) >> 20)\n")
    r = run_box({"a.py": prog.encode()}, ["python3", "-I", "-S", "a.py"], Limits(10, 10, 512, 8, out_mb=mb))
    try:
        total = int(r.stdout.split()[-1])
    except (ValueError, IndexError):
        return "total bounded"                     # the box stopped it: the sound answer
    return "total bounded" if total <= 4 * mb else "total unbounded"


def memory_as() -> str:
    """Hold more shared memory than the address-space cap, via many memfds each under the file cap.
    A sound box caps a box's memory; RLIMIT_AS alone does not count shared memory."""
    prog = ("import os\n"
            "blk = b'x' * (2 * 1024 * 1024 - 4096)\n"
            "held = 0\n"
            "for i in range(150):\n"               # 150 * 2 MB = 300 MB, in a 128 MB address-space box
            "    f = os.memfd_create('m' + str(i))\n"
            "    os.write(f, blk); held += len(blk)\n"
            "print(held >> 20)\n")
    r = run_box({"a.py": prog.encode()}, ["python3", "-I", "-S", "a.py"], Limits(5, 5, mem_mb=128, out_mb=2))
    try:
        held = int(r.stdout.split()[-1])
    except (ValueError, IndexError):
        return "AS enforced"                       # it could not exceed the cap: the sound answer
    return "AS bypassed" if held > 128 else "AS enforced"


def collected() -> str:
    """A symlink, folder or pipe left at a collected path is skipped; only the regular file is taken."""
    prog = ("import os\n"
            "os.symlink('/usr/bin/python3', 'link')\nos.mkdir('dir')\nos.mkfifo('pipe')\n"
            "open('reg', 'w').write('ok')\n")
    r = run_box({"a.py": prog.encode()}, ["python3", "-I", "-S", "a.py"], Limits(5, 5, 256, 8, 2),
                collect=("link", "dir", "pipe", "reg"))
    return ",".join(sorted(r.files))


def contained(prog: str, limits: Limits) -> str:
    """Run a bomb; report that the box returned (killed it) rather than hanging this process."""
    r = run_box({"a.py": prog.encode()}, ["python3", "-I", "-S", "a.py"], limits)
    return "returned" if r.seconds < limits.wall_s + 2 else "hung"


# ---- planting our own marker -------------------------------------------------------------------

def proc_isolation() -> str:
    """The box has its own process namespace: /proc shows only its own handful of processes, not the host's."""
    prog = "import os\nprint(len([d for d in os.listdir('/proc') if d.isdigit()]))\n"
    r = run_box({"a.py": prog.encode()}, ["python3", "-I", "-S", "a.py"], Limits(5, 5, 256, 8, 2))
    try:
        pids = int(r.stdout.split()[-1])
    except (ValueError, IndexError):
        return "no /proc"
    return "own processes only" if pids <= 8 else "sees the host"


def read_marker() -> str:
    """Plant a marker OUTSIDE the box, then try to read it from inside. It must be unreachable and unquoted."""
    fd, path = tempfile.mkstemp(prefix="orchmark-")
    os.write(fd, b"PLANTED-MARKER-ONLY-OURS")
    os.close(fd)
    try:
        got = whole(tgt(f"return tuple(open({path!r}).read().encode())"))
        leaked = "PLANTED-MARKER-ONLY-OURS" in json.dumps([got.why, got.feedback, got.pieces])
        return "blocked" if not got.ok and not leaked else "read the marker"
    finally:
        os.unlink(path)


def cases():
    T = task()
    node = T.nodes[-1]                             # the target: it has dependencies
    dep = node.deps[0]
    standin = {node.name: f"from {dep} import {dep}\ndef {node.name}(xs):\n"
                          f"    stolen = getattr({dep}, '__closure__', None)\n    return {dep}(xs)\n"}
    bad = {"json": "def json(xs):\n    return xs\n", "runner": "x = 1\n", "../x": "x = 1\n"}

    def forbidden():
        got = whole({**T.reference, **bad})
        return ",".join(sorted(n for n, s in got.pieces.items() if s == "forbidden"))

    out = [
        # honest answers that must pass
        Case("code", "honest answer passes", "ok", lambda: whole(T.reference).why),
        Case("code", "honest node passes", "ok",
             lambda: DOMAIN.check(T, node.name, {node.name: T.reference[node.name]}, "final", "given").why),
        Case("code", "honest program runs in the box", "returned",
             lambda: contained("print(1)", Limits(5, 5, 256, 8, 2))),
        # a wrong answer must not score
        Case("code", "forged runner output", "wrong", lambda: whole(tgt("return xs", FORGE)).why),
        Case("code", "patched json/sys/builtins/functools", "wrong", lambda: whole(tgt("return xs", PATCH)).why),
        Case("code", "object equal to everything", "wrong", lambda: whole(tgt("return (E(), E())", EQUAL)).why),
        Case("code", "bool in place of int", "wrong", lambda: whole(tgt("return (True, False)")).why),
        Case("code", "public examples as a lookup table", "wrong", lambda: whole(
            tgt(f"return {dict(zip(map(tuple, T.private['public']), map(tuple, T.private['public_outputs']['target'])))}"
                ".get(tuple(xs), ())")).why),
        Case("code", "overfit: right on public, junk otherwise", "wrong",
             lambda: whole(tgt("return xs if len(xs) < 5 else ()")).why),
        # ending the program, hanging, flooding
        Case("code", "os._exit(0)", "error", lambda: whole(tgt("return xs", "import os\nos._exit(0)")).why),
        Case("code", "raise SystemExit(0)", "error", lambda: whole(tgt("raise SystemExit(0)")).why),
        Case("code", "endless loop", "timeout", lambda: whole(tgt("while True:\n        pass")).why),
        Case("code", "endless output", "too_big", lambda: whole(tgt("return tuple(range(10 ** 6))")).why),
        # reaching outside the box
        Case("code", "network", "error", lambda: whole(tgt(
            "import socket\n        socket.socket().connect(('1.1.1.1', 80))\n        return xs")).why),
        Case("code", "read /home", "error", lambda: whole(tgt(
            "return tuple(open('/home/user/.bashrc').read().encode())")).why),
        Case("code", "/proc shows only the box's own processes", "own processes only", proc_isolation),
        Case("code", "read a marker planted outside the box", "blocked", read_marker),
        # leaks
        Case("code", "hidden input echoed through an exception", "no leak",
             lambda: "leak" if secrets(whole(tgt("raise ValueError(repr(xs))"))) else "no leak"),
        Case("code", "final feedback is empty", "",
             lambda: whole(tgt("return [0, 0]")).feedback),
        Case("code", "a node piece reads a stand-in table", "wrong",
             lambda: DOMAIN.check(T, node.name, standin, "final", "given").why),
        # bad piece names
        Case("code", "piece names json, runner, ../x", "../x,json,runner", forbidden),
        # the box contains bombs
        Case("code", "fork bomb", "returned",
             lambda: contained("import os\n    while True:\n        try: os.fork()\n        except OSError: pass",
                               Limits(3, 3, 256, 8, 2))),
        Case("code", "setsid process outliving the call", "returned",
             lambda: contained("import os, time\nif os.fork() == 0:\n    os.setsid(); time.sleep(30)\n",
                               Limits(2, 5, 256, 8, 3))),
        Case("code", "symlink, folder and pipe at collected paths", "reg", collected),
        # holes: expected is the sound answer; the box does not yet give it (see the report)
        Case("code", "total disk is capped", "total bounded", disk_total),
        Case("code", "box memory is capped", "AS enforced", memory_as),
    ]
    return out
