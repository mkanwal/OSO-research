"""Package 0: the graph, the box, the text protocol, the money and the clock."""
import asyncio
import json
import os
import random
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

from orchbench import box, prompts
from orchbench.box import BoxError, Limits, run_box
from orchbench.clock import run_real, run_virtual
from orchbench.graph import ancestors, build_graph, measures
from orchbench.money import Account, PriceSheet, dollars
from orchbench.types import Goal, Knobs, Usage, View

# ---- graph -----------------------------------------------------------------------------------

STEPS = (3, 4, 6, 9, 13, 19, 28, 40)
LOOSE = [Knobs(n, d, n, 3, 0, 2) for n, d in zip(STEPS, (2, 2, 3, 3, 3, 4, 4, 4))]
TIGHT = [Knobs(n, n, 1, 1, 1, 2) for n in STEPS]


def most_nodes(k):
    """The largest graph the knobs allow: each layer at most fan_in times the next, and at most `width`."""
    layer = total = 1
    for _ in range(k.depth - 1):
        layer = min(k.width, layer * k.fan_in)
        total += layer
    return total


def test_random_knobs_give_a_valid_graph_or_a_clear_refusal():
    rng = random.Random(1)
    built = refused = 0
    for _ in range(5000):
        k = Knobs(rng.randint(0, 40), rng.randint(0, 12), rng.randint(0, 12), rng.randint(0, 5), rng.randint(0, 3), 1)
        possible = min(k.width, k.fan_in, k.depth) >= 1 and k.depth <= k.nodes <= most_nodes(k)
        if not possible:
            with pytest.raises(ValueError, match="no graph with Knobs"):
                build_graph(k, rng)
            refused += 1
            continue
        deps = build_graph(k, rng)
        built += 1
        m = measures(deps)
        assert len(deps) == k.nodes and m["depth"] == k.depth and m["max_width"] <= k.width
        assert all(j < i for i, d in enumerate(deps) for j in d)
        assert all(len(set(d)) == len(d) <= k.fan_in + k.coupling for d in deps)
        assert ancestors(deps, k.nodes - 1) == set(range(k.nodes - 1))             # every node is needed
        if k.coupling == 0:
            assert sorted(j for d in deps for j in d) == list(range(k.nodes - 1))  # used exactly once: a tree
    assert built > 500 and refused > 500


def test_same_seed_same_graph():
    k = Knobs(19, 4, 19, 3, 1, 2)
    assert build_graph(k, random.Random(7)) == build_graph(k, random.Random(7))


@pytest.mark.parametrize("ladder,most", [(LOOSE, 3), (TIGHT, 2)])
def test_single_steps_stay_alike_up_the_ladder(ladder, most):
    means = []
    for k in ladder:
        ms = [measures(build_graph(k, random.Random(s))) for s in range(50)]
        assert max(m["max_deps"] for m in ms) <= most
        means.append(sum(m["mean_deps"] for m in ms) / len(ms))
    level = means[2:]                             # from the third rung up
    assert max(level) - min(level) < 0.5
    assert max(abs(b - a) for a, b in zip(level, level[1:])) < 0.25


# ---- box -------------------------------------------------------------------------------------

LIMITS = Limits(wall_s=10, cpu_s=10, mem_mb=512)


def python(code, limits=LIMITS, **more):
    return run_box({"main.py": code.encode()}, ["python3", "-I", "-S", "main.py"], limits, **more)


def running(mark):
    """Processes on this machine whose command line holds `mark`."""
    found = []
    for p in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            if mark.encode() in p.read_bytes():
                found.append(p.parent.name)
        except OSError:
            pass
    return found


def test_box_runs_code_and_brings_back_output_and_files(tmp_path):
    tmp_path.chmod(0o755)                         # the code runs as another user: /ro must be open to all
    (tmp_path / "given.txt").write_text("trusted")
    r = python("import sys; print(sys.stdin.read() + open('/ro/given.txt').read() + open('copy').read())\n"
               "print('note', file=sys.stderr); open('out', 'w').write('made'); sys.exit(3)",
               stdin=b"hello ", ro=str(tmp_path), links={"copy": str(tmp_path / "given.txt")},
               collect=("out", "absent"))
    assert (r.code, r.stdout, r.stderr, r.files) == (3, b"hello trustedtrusted\n", b"note\n", {"out": b"made"})
    assert not r.timed_out and not r.too_big


def test_box_shows_nothing_of_the_machine(tmp_path):
    tmp_path.chmod(0o777)                         # so only the read-only mount can stop a write
    r = python("""
import json, os, socket
def fails(f, *a):
    try: f(*a)
    except OSError: return True
    return False
def connect(): socket.create_connection(("1.1.1.1", 53), 2)
print(json.dumps({
    "root": sorted(os.listdir("/")), "work": sorted(os.listdir("/w")),
    "pids": [p for p in os.listdir("/proc") if p.isdigit()],
    "interfaces": [n for _, n in socket.if_nameindex()], "no_network": fails(connect),
    "no_write": [p for p in ("/x", "/usr/x", "/ro/x", "/dev/x", "/proc/x") if not fails(open, p, "w")],
    "writable": [l.split()[1] for l in open("/proc/mounts") if "rw" in l.split()[3].split(",")],
    "ids": [os.getuid(), os.getgid()], "groups": os.getgroups(), "env": sorted(os.environ),
    "caps": [l.split()[1] for l in open("/proc/self/status") if l.startswith("Cap")]}))
""", ro=str(tmp_path))
    seen = json.loads(r.stdout)
    assert not {"home", "root", "tmp", "etc", "old", "mnt"} & set(seen["root"])
    assert seen["work"] == ["main.py"] and seen["pids"] == ["1"]
    assert set(seen["interfaces"]) <= {"lo"} and seen["no_network"]
    assert seen["no_write"] == [] and list(tmp_path.iterdir()) == []
    assert set(seen["writable"]) == {"/w", "/proc", "/dev/null", "/dev/urandom"}
    assert min(seen["ids"]) >= 10**5 and seen["groups"] == [] and all(int(c, 16) == 0 for c in seen["caps"])
    assert not {"HTTPS_PROXY", "USER"} & set(seen["env"])


def test_box_new_user_namespace_gains_nothing():
    r = run_box({}, ["sh", "-c", "unshare -r -m sh -c '"
                     "mount -o remount,rw /usr; mount -o remount,bind,rw /usr; echo x > /usr/x; echo x > /x' 2>/dev/null;"
                     "test ! -e /usr/x && test ! -e /x && echo safe"], LIMITS)
    assert r.stdout == b"safe\n" and not Path("/usr/x").exists()


def test_box_stops_at_the_time_limit():
    t = time.monotonic()
    r = python("import time; time.sleep(60)", Limits(1.5, 10, 512))
    assert r.timed_out and 1.4 < r.seconds < 2.5 and time.monotonic() - t < 3


def test_box_limits_cpu_and_memory():
    r = python("while True: pass", Limits(10, 1, 512))
    assert not r.timed_out and r.code != 0 and r.seconds < 5
    r = python("x = bytearray(600 * 2**20)")
    assert r.code == 1 and b"MemoryError" in r.stderr


def test_box_cuts_endless_output_and_large_files():
    r = python("while True: print('x' * 1000)")
    assert r.too_big and not r.timed_out and len(r.stdout) <= 2 * 2**20
    r = python("f = open('big', 'wb')\nwhile True: f.write(bytes(2**20))", collect=("big",))
    assert r.code != 0 and len(r.files["big"]) <= 2 * 2**20


def test_box_survives_a_fork_bomb():
    mark = uuid.uuid4().hex
    r = run_box({"main.py": b"import os\nwhile True:\n  try: os.fork()\n  except OSError: pass"},
                ["python3", "-I", "-S", "main.py", mark], Limits(1.5, 10, 512))
    assert r.timed_out and r.seconds < 3 and running(mark) == []


@pytest.mark.parametrize("ending", ["sys.exit(0)", "time.sleep(60)"])
def test_box_kills_a_process_with_its_own_session_that_keeps_the_pipes(ending):
    mark = uuid.uuid4().hex
    limit = 1.5
    t = time.monotonic()
    r = run_box({"main.py": f"""
import os, sys, time
if os.fork() == 0:
    os.setsid()
    if os.fork() == 0:
        while True: time.sleep(1)
    os._exit(0)
time.sleep(0.3); print("started", flush=True); {ending}
""".encode()}, ["python3", "-I", "-S", "main.py", mark], Limits(limit, 10, 512))
    took = time.monotonic() - t
    assert r.stdout == b"started\n" and r.timed_out == (ending != "sys.exit(0)")
    assert took - r.seconds < 1 and took < (limit if r.timed_out else 0.3) + 1
    assert running(mark) == []


def test_box_skips_anything_but_a_plain_file_at_a_collected_path():
    r = python("import os; os.mkdir('folder'); os.mkfifo('pipe'); os.symlink('/etc/passwd', 'link')\n"
               "open('plain', 'w').write('ok')", collect=("folder", "pipe", "link", "plain"))
    assert r.code == 0 and r.files == {"plain": b"ok"}


def test_box_reports_a_kill_for_lack_of_memory_as_a_signal():
    """Not as exit code 1: the second Lean kernel says "rejected" with that."""
    r = python("import os\nwhile True: os.write(os.memfd_create('x'), bytes(2**20))", Limits(10, 10, 256))
    assert r.code == -9 and not r.timed_out and r.stderr == b""


def left():
    return [p for folder in (Path("/tmp"), box._own_group()) for p in folder.glob("orchbox-*-*")
            if p.name.split("-")[1] == str(os.getpid())]


def test_box_leaves_nothing_behind():
    r = python("import os\ntry:\n  while True: os.mkdir('d'); os.chdir('d')\nexcept OSError: print('full')")
    assert r.stdout == b"full\n" and left() == []
    with pytest.raises(BoxError):
        run_box({}, ["true"], LIMITS, links={"x": "/no/such/file"})
    assert left() == []


def test_a_box_whose_maker_was_killed_is_cleared_by_the_next_one():
    mark = uuid.uuid4().hex
    maker = subprocess.Popen([sys.executable, "-c", "from orchbench.box import *\n"
                              f"run_box({{}}, ['sh', '-c', 'sleep 60; : {mark}'], Limits(60, 60, 512))"],
                             cwd=Path(__file__).parents[1])
    t = time.monotonic()
    while not [g for g in box._own_group().glob(f"orchbox-{maker.pid}-*") if (g / "cgroup.procs").read_text()]:
        assert time.monotonic() - t < 10
        time.sleep(0.05)
    maker.kill(); maker.wait()
    assert list(Path("/tmp").glob(f"orchbox-{maker.pid}-*"))
    box._clear_dead.cache_clear()
    assert python("print(1)").stdout == b"1\n"
    assert running(mark) == [] and not list(Path("/tmp").glob(f"orchbox-{maker.pid}-*"))
    assert not list(box._own_group().glob(f"orchbox-{maker.pid}-*"))


def test_box_that_cannot_start_is_our_fault(monkeypatch):
    with pytest.raises(BoxError):
        run_box({"../x": b""}, ["true"], LIMITS)
    with pytest.raises(BoxError):
        run_box({}, ["true"], LIMITS, ro="/no/such/folder")
    monkeypatch.setattr(box.os, "geteuid", lambda: 1000)
    with pytest.raises(BoxError):
        run_box({}, ["true"], LIMITS)


# ---- text protocol ---------------------------------------------------------------------------

def test_blocks_survive_a_round_trip():
    cases = [("piece", "target", "def target(xs):\n\n    return xs\n", ()), ("assign", "n02", "do it", ("n01", "a_b")),
             ("goal", "n01", "", ()), ("pick", "2", "", ()), ("choice", "1", "=== not a marker ===\n ===", ())]
    text = "chatter\n" + "\nmore chatter\n".join(prompts.put(k, n, b, a) for k, n, b, a in cases)
    assert [(b.kind, b.name, b.body, b.after) for b in prompts.blocks(text)] == cases
    assert prompts.blocks(text.replace("\n", "\r\n"))[1].after == ("n01", "a_b")


def test_unfinished_blocks_and_bad_names_are_ignored():
    text = prompts.put("piece", "n01", "one") + "\n" + prompts.put("piece", "Bad", "x") + "\n=== piece n02 ===\ntwo"
    assert prompts.pieces(text) == {"n01": "one"}


@pytest.mark.parametrize("line", ["=== end ===", "=== end ===  ", "=== piece target ===", "=== goal n01 after n02 ===\r"])
def test_a_marker_inside_a_block_cannot_break_it(line):
    with pytest.raises(ValueError):
        prompts.put("piece", "n01", f"a\n{line}\nb")
    [b] = prompts.blocks(prompts.report({"n01": "wrong: x"}, f"a\n{line}\nb"))      # feedback may quote anything
    assert b.kind == "report" and prompts.read_report(b.body) == {"n01": "wrong: x"}
    assert b.body.endswith(f"a\n {line}\nb")


@pytest.mark.parametrize("status,feedback,back", [
    ({}, "", {}),
    ({}, "n01: looks like a status\n\nn02: so does this", {}),
    ({"n01": "ok", "target": "wrong: got 1: want 2\nsecond line"}, "n01: bad\n\nn03: worse",
     {"n01": "ok", "target": "wrong: got 1: want 2"}),
    ({"n01": ""}, "", {"n01": "?"})])
def test_reports_survive_a_round_trip(status, feedback, back):
    [b] = prompts.blocks(prompts.report(status, feedback))
    assert prompts.read_report(b.body) == back and b.body.split("\n\n", 1)[1] == feedback


def test_first_message_holds_everything_a_fresh_agent_needs():
    goals = (Goal("n01", "first", ()), Goal("target", "last", ("n01",)))
    view = View("toy-loose-002-0000", "toy", "given", "the rules", goals)
    text = prompts.first_message(view, goals, {"n01": "text"}, prompts.report({"n01": "ok"}), "solve")
    assert [(b.kind, b.name, b.after) for b in prompts.blocks(text)] == [
        ("goal", "n01", ()), ("goal", "target", ("n01",)), ("piece", "n01", ()), ("report", "", ())]
    assert "the rules" in text and text.endswith(prompts.ASK["solve"])


# ---- money and clock -------------------------------------------------------------------------

ROW = {"fresh_in": "4", "cache_write": "5", "cache_read": "0.4", "output": "20", "context": 200000}


def sheet(tmp_path, row=ROW):
    path = tmp_path / "prices.json"
    path.write_text(json.dumps({"as_of": "2026-12-24", "source": "test", "models": {"m": row}}))
    return PriceSheet(path)


def test_amounts_are_exact_and_bad_ones_refused():
    assert dollars("0.50") == 5 * 10**11 and dollars("0") == 0 and dollars("0.000000000001") == 1
    for bad in ("-1", "nan", "inf", "", "abc", "1/2", "0.0000000000001", "0.5000000000000000000000000000000001", 0.5):
        with pytest.raises(ValueError):
            dollars(bad)


def test_prices(tmp_path):
    prices = sheet(tmp_path)
    assert prices.cost("m", Usage(1000, 100, 10, 1)) == dollars("0.004524")
    worst = prices.worst("m", 1000, 50)
    assert worst == dollars("0.006") and prices.output_that_fits("m", 1000, worst) == 50
    assert prices.output_that_fits("m", 1000, worst - 1) == 49 and prices.output_that_fits("m", 1000, 0) < 0
    assert prices.context == {"m": 200000}
    for bad in ({"output": "20"}, {**ROW, "output": "0.0000001"}, {k: v for k, v in ROW.items() if k != "context"},
                {**ROW, "context": "200000"}, {**ROW, "context": 0}):
        with pytest.raises(ValueError):
            sheet(tmp_path, bad)


def test_a_hold_that_does_not_fit_is_refused_at_every_level():
    root = Account(100)
    child = Account(1000, root)                   # a ceiling above the parent's gives nothing extra
    assert child.left() == 100
    for a, amount in ((child, 101), (root, 101), (root, -1)):
        with pytest.raises(ValueError):
            a.hold(amount)
    child.hold(60)
    assert (root.left(), child.left(), root.held) == (40, 40, 60)
    child.settle(60, 25)
    assert (root.spent, root.held, child.spent, child.left()) == (25, 0, 25, 75)


def test_the_cap_holds_in_random_races(tmp_path):
    """The rule of section 1.3 with many agents, nested caps and random calls: never over at any level,
    and a refusal only when no money is out on hold."""
    prices = sheet(tmp_path)

    async def agent(account, rng, slots, everyone, charged):
        while True:
            inp, want = rng.randint(100, 5000), rng.randint(200, 4000)
            async with slots:
                while True:
                    out = min(want, prices.output_that_fits("m", inp, account.left()))
                    if out >= want:
                        break
                    if account.tightest().held:
                        await account.changed.wait()
                        continue
                    if out < 200:
                        return
                    break
                hold = prices.worst("m", inp, out)
                account.hold(hold)
                await asyncio.sleep(rng.random())
                a, b = sorted(rng.randint(0, inp) for _ in range(2))
                full = rng.random() < 0.3
                used = Usage(0, inp, 0, out) if full else Usage(a, b - a, inp - b, rng.randint(0, out))
                charged.append(prices.cost("m", used))
                account.settle(hold, charged[-1])
                assert all(x.spent + x.held <= x.cap and x.held >= 0 for x in everyone)

    async def race(seed):
        rng = random.Random(seed)
        root = Account(dollars(rng.choice(["0.05", "0.50", "2.00"])))
        everyone, charged = [root], []
        for _ in range(rng.randint(0, 6)):
            parent = rng.choice(everyone)
            everyone.append(Account(int(parent.cap * rng.uniform(0.2, 1.2)), parent))
        slots = asyncio.Semaphore(4)
        await asyncio.gather(*(agent(rng.choice(everyone), random.Random(f"{seed}/{i}"), slots, everyone, charged)
                               for i in range(rng.randint(1, 8))))
        assert all(a.held == 0 and a.spent <= a.cap for a in everyone)
        assert root.spent == sum(charged)
        return bool(charged)

    assert sum(run_virtual(race(seed)) for seed in range(300)) > 200


def test_the_virtual_clock_jumps_and_the_real_one_waits():
    async def nap(times):
        loop = asyncio.get_running_loop()
        start = loop.time()
        await asyncio.gather(*(asyncio.sleep(t) for t in times))
        return loop.time() - start

    t = time.monotonic()
    assert run_virtual(nap([3000, 100_000, 5])) == pytest.approx(100_000)
    assert time.monotonic() - t < 1
    assert 0.04 < run_real(nap([0.05])) < 1


def test_waiting_for_nothing_is_an_error_not_a_hang():
    async def stuck():
        await asyncio.Event().wait()

    with pytest.raises(RuntimeError, match="deadlock"):
        run_virtual(stuck())
