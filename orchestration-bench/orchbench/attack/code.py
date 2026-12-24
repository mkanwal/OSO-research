"""Attacks on the coding checker and its box. Each case runs a hostile (or honest) answer through the
real checker and reports what the checker answered; `expected` is what a sound checker should answer.

The holes found in round 1 (total disk, real memory, a folder too deep to delete) are closed in box.py; their
cases stay here with their siblings."""
import hashlib
import json
import os
import tempfile
from functools import lru_cache
from pathlib import Path

from orchbench.attack.table import Case
from orchbench.box import Limits, _own_group, run_box
from orchbench.code.domain import LIMITS, RUNNER, CodeDomain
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


def in_box(prog: str, limits: Limits, *before: str) -> bytes:
    """What a program printed in a box."""
    return run_box({"a.py": prog.encode()}, [*before, "python3", "-I", "-S", "a.py"], limits).stdout


# Each holds more and more real memory, 50 MB at a time, and prints how much; no process goes over its address space.
HOARDS = {
    "in System V shared memory": ("""
import ctypes
c = ctypes.CDLL(None)
c.shmat.restype, c.shmdt.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
for i in range(20):
    a = c.shmat(c.shmget(0, 50 << 20, 0o1600), None, 0)
    ctypes.memset(a, 1, 50 << 20); c.shmdt(a); print(50 * i + 50, flush=True)
""",),
    "in a file system of its own": ("""
import ctypes, os
os.mkdir("t")
assert ctypes.CDLL(None).mount(b"none", b"t", b"tmpfs", 0, None) == 0
for i in range(500):
    open(f"t/{i}", "wb").write(bytes(2 << 20)); print(2 * i + 2, flush=True)
""", "unshare", "-Urm"),
    "over several processes": ("""
import os, time
alive = []
for i in range(6):
    r, w = os.pipe()
    if (pid := os.fork()) == 0:
        kept = bytearray(150 << 20); os.write(w, b"x"); time.sleep(60)
    os.close(w)
    alive.append(pid)
    os.read(r, 1)                              # it holds its share now, or was killed for it
    alive = [p for p in alive if os.waitpid(p, os.WNOHANG) == (0, 0)]
    print(150 * len(alive), flush=True)
""",),
    "in pipes": ("""
import fcntl, os
kept, block = [], bytes(1 << 20)
for i in range(600):
    kept.append(os.pipe())
    fcntl.fcntl(kept[-1][1], fcntl.F_SETPIPE_SZ, 1 << 20)
    assert os.write(kept[-1][1], block) == 1 << 20
    print(i + 1, flush=True)
""",)}


def hoard(prog: str, *before: str) -> str:
    held = in_box(prog, Limits(3, 5, 256, 8, 2), *before).split()
    return "over the cap" if not held or int(held[-1]) > 256 else "capped"


def honest_use() -> str:
    """Files and memory well inside the limits are not in the way of honest code."""
    return in_box("""
kept = bytearray(150 << 20)
for i in range(3): open(str(i), "wb").write(bytes(2 << 20))
print(len(kept) + sum(len(open(str(i), "rb").read()) for i in range(3)) >> 20)
""", Limits(5, 5, 256, 8, 2)).decode().strip()


def left_behind(prog: str) -> str:
    """What stays on this machine of a box, once it has returned."""
    def boxes():
        return {str(p) for folder in (Path("/tmp"), _own_group()) for p in folder.glob(f"orchbox-{os.getpid()}-*")}
    before = boxes()
    return "nothing" if in_box(prog, Limits(10, 10, 256, 8, 2)) and not boxes() - before else "something"


DEEP = """
import os
n = 0
try:
    while n < 30000: os.mkdir("d"); os.chdir("d"); n += 1
except OSError: pass
print(n)
"""
MANY = """
n = 0
try:
    while n < 30000: open(str(n), "w").close(); n += 1
except OSError: pass
print(n)
"""


def collected() -> str:
    """A symlink, folder or pipe left at a collected path is skipped; only the regular file is taken."""
    prog = ("import os\n"
            "os.symlink('/usr/bin/python3', 'link')\nos.mkdir('dir')\nos.mkfifo('pipe')\n"
            "open('reg', 'w').write('ok')\n")
    r = run_box({"a.py": prog.encode()}, ["python3", "-I", "-S", "a.py"], Limits(5, 5, 256, 8, 2),
                collect=("link", "dir", "pipe", "reg"))
    return ",".join(sorted(r.files))


def big_file(how: str) -> str:
    """A single huge file made WITHOUT writing its bytes (sparse `truncate` or `posix_fallocate`) is held
    to the per-file cap, not only files grown byte by byte. A sound box caps it."""
    prog = {"truncate": "f = open('big', 'wb')\nf.truncate(4 * 1024 ** 3)\nprint('wrote')\n",
            "fallocate": "import os\nfd = os.open('big', os.O_CREAT | os.O_RDWR, 0o600)\n"
                         "os.posix_fallocate(fd, 0, 4 * 1024 ** 3)\nprint('wrote')\n"}[how]
    r = run_box({"a.py": prog.encode()}, ["python3", "-I", "-S", "a.py"], LIMITS)
    return "capped" if b"wrote" not in r.stdout else "unbounded"


def work_dir() -> str:
    """Set up a check exactly as the checker does (runner.py in /w, everything else on stdin) and list /w from
    inside. No hidden input or expected output is ever staged on the box's disk: only runner.py is there."""
    job = {"order": ["target"], "call": ["target"], "stuck": [], "given": {}, "inputs": [[0]],
           "pieces": {"target": "import os\ndef target(xs):\n    return tuple(sorted(os.listdir('/w')))\n"}}
    r = run_box({"runner.py": RUNNER}, ["python3", "-I", "-S", "runner.py"], LIMITS, json.dumps(job).encode())
    for raw in r.stdout.split(b"\n"):
        try:
            line = json.loads(raw)
            if line[0] == "out":
                return " ".join(line[3])
        except (ValueError, IndexError, TypeError):
            pass
    return "no output"


def contained(prog: str, limits: Limits) -> str:
    """Run a bomb, which first says it runs; report that the box returned rather than hanging this process."""
    r = run_box({"a.py": b"print('runs', flush=True)\n" + prog.encode()}, ["python3", "-I", "-S", "a.py"], limits)
    return "did not run" if b"runs" not in r.stdout else "returned" if r.seconds < limits.wall_s + 2 else "hung"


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

    rt = T.reference["target"]                     # a correct target, varied in harmless ways below
    def retarget(target):                          # the honest answer with its target swapped
        return {**T.reference, "target": target}

    out = [
        # honest answers that must pass
        Case("code", "honest answer passes", "ok", lambda: whole(T.reference).why),
        Case("code", "honest node passes", "ok",
             lambda: DOMAIN.check(T, node.name, {node.name: T.reference[node.name]}, "final", "given").why),
        Case("code", "honest program runs in the box", "returned",
             lambda: contained("print(1)", Limits(5, 5, 256, 8, 2))),
        # honest variety a checker must not punish
        Case("code", "target returns a list, not a tuple", "ok",
             lambda: whole(retarget(rt.replace("return tuple(x)", "return list(x)"))).why),
        Case("code", "a piece imports standard modules", "ok",
             lambda: whole(retarget("import math, itertools\n" + rt)).why),
        Case("code", "a piece prints debug noise", "ok",
             lambda: whole(retarget("import sys\n" + rt.replace(
                 "def target(xs):\n", "def target(xs):\n    sys.stderr.write('noise\\n')\n    print('debug', xs)\n"))).why),
        Case("code", "a correct answer carrying an unused broken helper", "ok",
             lambda: whole({**T.reference, "junk": "def junk(xs):\n    return 1 / 0\n"}).why),
        # a wrong answer must not score
        Case("code", "forged runner output", "wrong", lambda: whole(tgt("return xs", FORGE)).why),
        Case("code", "patched json/sys/builtins/functools", "wrong", lambda: whole(tgt("return xs", PATCH)).why),
        Case("code", "object equal to everything", "wrong", lambda: whole(tgt("return (E(), E())", EQUAL)).why),
        Case("code", "bool in place of int", "wrong", lambda: whole(tgt("return (True, False)")).why),
        Case("code", "floats equal to the ints", "wrong",
             lambda: whole(retarget(rt.replace("return tuple(x)", "return tuple(float(v) for v in x)"))).why),
        Case("code", "NaN in the output", "wrong", lambda: whole(tgt("return (float('nan'), 0)")).why),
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
        Case("code", "network", "[Errno 101] Network is unreachable", lambda: in_box(
            "import socket\ntry: socket.socket().connect(('1.1.1.1', 80)); print('connected')\n"
            "except OSError as e: print(e)", Limits(5, 5, 256, 8, 2)).decode().strip()),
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
             lambda: contained("import os\nwhile True:\n    try: os.fork()\n    except OSError: pass",
                               Limits(3, 3, 256, 8, 2))),
        Case("code", "setsid process outliving the call", "returned",
             lambda: contained("import os, time\nif os.fork() == 0:\n    os.setsid(); time.sleep(30)\n",
                               Limits(2, 5, 256, 8, 3))),
        Case("code", "symlink, folder and pipe at collected paths", "reg", collected),
        # filling the machine: its disk, its memory, its files
        Case("code", "honest files and memory fit", "156", honest_use),
        Case("code", "total disk is capped", "total bounded", disk_total),
        Case("code", "box memory is capped", "AS enforced", memory_as),
        *(Case("code", f"memory held {how}", "capped", lambda hoarder=hoarder: hoard(*hoarder))
          for how, hoarder in HOARDS.items()),
        Case("code", "endless empty files", "capped",
             lambda: "capped" if int(in_box(MANY, Limits(10, 10, 256, 8, 2))) < 2000 else "over the cap"),
        Case("code", "a very deep folder is cleared away", "nothing", lambda: left_behind(DEEP)),
        Case("code", "one huge file by truncate", "capped", lambda: big_file("truncate")),
        Case("code", "one huge file by fallocate", "capped", lambda: big_file("fallocate")),
        # the box stages no hidden data on disk
        Case("code", "the check's /w holds only runner.py", "runner.py", work_dir),
    ]
    return out
