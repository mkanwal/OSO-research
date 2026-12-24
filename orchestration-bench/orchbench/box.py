"""Runs untrusted code: no network, no view of the machine, one writable folder, hard limits."""
import os, random, shutil, signal, stat, subprocess, tempfile, threading, time
from dataclasses import dataclass, field
from pathlib import Path

SCRIPT = Path(__file__).with_name("box.sh")
SLOTS = 4                                # boxes running at once in this process
_slots = threading.Semaphore(SLOTS)


class BoxError(Exception):
    """The box itself could not start: our fault, never the agent's."""


@dataclass(frozen=True)
class Limits:
    wall_s: float
    cpu_s: int
    mem_mb: int          # address space; Lean needs 16000 here plus its own `-M`
    procs: int = 8
    out_mb: int = 2      # largest file and largest stdout


@dataclass(frozen=True)
class BoxResult:
    code: int            # exit code; negative = ended by that signal; no meaning if timed_out or too_big
    stdout: bytes        # cut at out_mb
    stderr: bytes
    files: dict = field(default_factory=dict)      # the `collect` files that exist, as bytes
    seconds: float = 0.0       # running, without the wait for a free slot
    timed_out: bool = False
    too_big: bool = False


def run_box(work: dict[str, bytes], cmd: list[str], limits: Limits, stdin: bytes = b"",
            ro: str | None = None, links: dict[str, str] = {}, collect: tuple[str, ...] = ()) -> BoxResult:
    """`work`: files to write into /w. `links`: name in /w -> trusted file on this machine, copied in.
    `ro`: folder shown read-only at /ro (its bin/ is on PATH)."""
    if os.geteuid() != 0:
        raise BoxError("the box needs root")
    top = tempfile.mkdtemp(prefix="orchbox-", dir="/tmp")
    try:
        with _slots:
            return _run(Path(top) / "w", work, cmd, limits, stdin, ro, links, collect)
    finally:
        shutil.rmtree(top, ignore_errors=True)


def _run(w, work, cmd, limits, stdin, ro, links, collect):
    w.mkdir()
    uid = random.SystemRandom().randrange(10**5, 10**9)   # own id, so the process limit is per box
    for name, data in work.items():
        if "/" in name or name.startswith("."):
            raise BoxError(f"bad file name {name!r}")
        (w / name).write_bytes(data)
    for name, src in links.items():
        shutil.copy(src, w / name)
    for p in (w, *w.iterdir()):
        os.chown(p, uid, uid)
    marker = b"box-ready\n"
    args = ["unshare", "-m", "-n", "-p", "-i", "-u", "-f", "--kill-child", "sh", str(SCRIPT), str(w), ro or "-",
            str(limits.cpu_s), str(limits.mem_mb), str(limits.procs), str(limits.out_mb), str(uid),
            "sh", "-c", 'echo box-ready >&2; exec "$@"', "sh", *cmd]
    cap = limits.out_mb * 1024 * 1024
    t0 = time.monotonic()
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         start_new_session=True)
    bufs, big = {"o": bytearray(), "e": bytearray()}, []

    def kill():
        # The box's first process: when it dies the kernel kills everything in its process namespace,
        # whatever sessions or groups the code inside has made. Before it exists, kill the launcher.
        try:
            first = Path(f"/proc/{p.pid}/task/{p.pid}/children").read_text().split()
            for pid in first:
                os.kill(int(pid), signal.SIGKILL)
            if not first:
                os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, FileNotFoundError):
            pass

    def read(f, k):
        while chunk := f.read1(65536):
            bufs[k] += chunk
            if len(bufs[k]) > cap:
                big.append(k); kill(); return

    def write():
        try:
            p.stdin.write(stdin); p.stdin.close()
        except (BrokenPipeError, OSError):
            pass

    ts = [threading.Thread(target=read, args=(p.stdout, "o"), daemon=True),
          threading.Thread(target=read, args=(p.stderr, "e"), daemon=True), threading.Thread(target=write, daemon=True)]
    for t in ts:
        t.start()
    timed_out = False
    try:
        p.wait(limits.wall_s)
    except subprocess.TimeoutExpired:
        timed_out = True; kill()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            raise BoxError("could not stop the box") from None
    seconds = time.monotonic() - t0
    for t in ts[:2]:
        t.join(1)
    err = bytes(bufs["e"])
    if marker not in err:
        raise BoxError(err.decode(errors="replace")[-500:] or "box did not start")
    files = {}
    for name in collect:
        try:
            fd = os.open(w / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except OSError:
            continue
        if not stat.S_ISREG(os.fstat(fd).st_mode):        # a folder, pipe or device put there by the code
            os.close(fd)
            continue
        with os.fdopen(fd, "rb") as f:
            files[name] = f.read(200 * 1024 * 1024)
    return BoxResult(p.returncode, bytes(bufs["o"][:cap]), err.replace(marker, b"", 1), files,
                     seconds, timed_out, bool(big))
