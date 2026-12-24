"""Runs untrusted code: no network, no view of the machine, one writable folder, hard limits."""
import os, random, secrets, shutil, signal, stat, subprocess, threading, time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

SCRIPT = Path(__file__).with_name("box.sh")
SLOTS = 4                                # boxes running at once in this process
_slots = threading.Semaphore(SLOTS)
KILLED = b"unshare: sigprocmask unblock failed: Invalid argument\n"    # what unshare says, and leaves with 1, when
                                         # the first process of the box was killed outright, as for lack of memory
RAM_MB = 3300                            # the most real memory of one box, so that four fit in 15 GB


class BoxError(Exception):
    """The box itself could not start: our fault, never the agent's."""


@dataclass(frozen=True)
class Limits:
    wall_s: float
    cpu_s: int
    mem_mb: int          # address space per process; Lean needs 16000 here plus its own `-M`. Real memory of the
                         # whole box, its files and shared memory included: the same, but at most RAM_MB
    procs: int = 8
    out_mb: int = 2      # largest file and largest stdout; what the code adds to /w is at most 4 times this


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
    for name in work:
        if "/" in name or name.startswith("."):
            raise BoxError(f"bad file name {name!r}")
    _clear_dead()
    name = f"orchbox-{os.getpid()}-{secrets.token_hex(4)}"
    w, group = Path("/tmp") / name, _own_group() / name
    with _slots:
        try:
            uid = _prepare(w, group, work, limits, links)
            return _run(w, group, uid, cmd, limits, stdin, ro, collect)
        finally:
            _clear(w, group)


def _own_group() -> Path:
    """This process's memory group. A box's group is made inside it, so a box can only get less than we have."""
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        _, kinds, path = line.split(":", 2)
        if "memory" in kinds.split(","):
            return Path(f"/sys/fs/cgroup/memory{path}")
    raise BoxError("the box needs the memory controller of cgroup v1 to limit memory")


def _prepare(w, group, work, limits, links) -> int:
    """Makes the memory group and /w, a file system in memory of fixed size, and fills it. Returns the box's user id."""
    uid = random.SystemRandom().randrange(10**5, 10**9)   # own id, so the process limit is per box
    try:
        sizes = [len(data) for data in work.values()] + [os.path.getsize(src) for src in links.values()]
        size = 4 * limits.out_mb * 1024 * 1024 + sum(n + 4096 for n in sizes)
        group.mkdir()
        (group / "memory.limit_in_bytes").write_text(str(min(limits.mem_mb, RAM_MB) * 1024 * 1024))
        w.mkdir(0o700)
        subprocess.run(["mount", "-t", "tmpfs", "-o", f"size={size},nr_inodes={1000 + len(sizes)},"
                        f"mode=700,uid={uid},gid={uid},nosuid,nodev", "none", str(w)], check=True, capture_output=True)
        for name, data in work.items():
            (w / name).write_bytes(data)
        for name, src in links.items():
            shutil.copy(src, w / name)
        for p in w.iterdir():
            os.chown(p, uid, uid)
    except (OSError, subprocess.CalledProcessError) as e:
        raise BoxError(f"could not prepare the box: {e} {getattr(e, 'stderr', '')}") from e
    return uid


def _clear(w, group):
    """Takes away the box's files, whatever their number or depth, and its group with anything left running in it."""
    subprocess.run(["umount", "-l", str(w)], capture_output=True)
    for _ in range(100):
        try:
            if w.exists():
                w.rmdir()
            if not group.exists():
                return
            for pid in (group / "cgroup.procs").read_text().split():
                os.kill(int(pid), signal.SIGKILL)
            group.rmdir()
        except OSError:
            time.sleep(0.05)
    raise BoxError(f"could not clear {w} and {group}")


@lru_cache
def _clear_dead():
    """Once per process: takes away boxes whose maker was killed before it could."""
    for name in {p.name for folder in (Path("/tmp"), _own_group()) for p in folder.glob("orchbox-*-*")}:
        maker = name.split("-")[1]
        if maker.isdigit() and not Path("/proc", maker).exists():
            _clear(Path("/tmp") / name, _own_group() / name)


def _run(w, group, uid, cmd, limits, stdin, ro, collect):
    marker = b"box-ready\n"
    args = ["unshare", "-m", "-n", "-p", "-i", "-u", "-f", "--kill-child", "sh", str(SCRIPT), str(w), ro or "-",
            str(limits.cpu_s), str(limits.mem_mb), str(limits.procs), str(limits.out_mb), str(uid),
            str(group), "sh", "-c", 'echo box-ready >&2; exec "$@"', "sh", *cmd]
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
    code, err = p.returncode, bytes(bufs["e"])
    if code == 1 and err.endswith(KILLED):
        code, err = -signal.SIGKILL, err.removesuffix(KILLED)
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
    return BoxResult(code, bytes(bufs["o"][:cap]), err.replace(marker, b"", 1), files,
                     seconds, timed_out, bool(big))
