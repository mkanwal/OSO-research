"""Checks a run's log on its own: this file recomputes the money and shares no code with money.py."""
import hashlib
import json
import re
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

COLUMNS = ("fresh_in", "cache_write", "cache_read", "output")
UNIT = 10**12                       # money is counted in 1e-12 dollars
NO_TEXT = hashlib.sha256(b"").hexdigest()
ATTEMPTS = ("", ".r2", ".r3")       # a run, and those that may follow it while it is void
CHECK_LIMIT_S = {"code": 10, "lean": 600, "toy": 1, "toy-quiet": 1}


def audit_run(log: Path, prices: Path) -> list[str]:
    """Problems; [] = clean. Of a void run only: the log is complete and shows the cause given in `stop`."""
    try:
        return _problems(Path(log), Path(prices))
    except (OSError, ValueError, LookupError, TypeError, AttributeError) as e:
        return [f"cannot read the log: {type(e).__name__}: {e}"]


def _problems(log: Path, prices: Path) -> list[str]:
    events = [json.loads(line) for line in log.read_text().splitlines()]
    if not events or events[0]["e"] != "start" or events[-1]["e"] != "end":
        return ["the log is not complete"]
    if [e["n"] for e in events] != list(range(1, len(events) + 1)):
        return ["lines are missing, added or out of order"]
    if Counter(e["e"] for e in events)["end"] > 1:
        return ["the log goes on after its end"]
    spec, end = events[0]["spec"], events[-1]
    calls, checks, refused, notes = ([e for e in events if e["e"] == kind]
                                     for kind in ("call", "check", "refused", "note"))
    notes = [n for n in notes if "by" not in n]             # ours; those of a setup prove nothing
    no_money = [r for r in refused if r["why"] == "money"]
    if end["status"] == "void":
        return [] if _shows(end["stop"], calls, checks, notes) else [f"the log does not show the cause: {end['stop']}"]

    raw = prices.read_bytes()
    if hashlib.sha256(raw).hexdigest() != events[0]["price_sha"]:
        return ["the price sheet is not the one the run used"]
    sheet = json.loads(raw)["models"]
    bad = []
    told = {**{k: spec[k] for k in ("run_id", "setup", "budget_usd", "task_id")}, "reveal": spec["settings"]["reveal"]}
    bad += [f"`{k}` is not what the run was started with" for k, v in told.items() if end[k] != v]
    if spec["run_id"] != log.stem:
        bad.append("the log is of another run than its name says")
    if not re.fullmatch(re.escape(f"{end['domain']}-{end['kind']}-{end['steps']:03d}-") + r"\d+", end["task_id"]):
        bad.append("domain, kind and steps are not those in the task id")
    if sorted(c["call"] for c in calls) != list(range(1, len(calls) + 1)):
        bad.append("call numbers are not 1, 2, 3, ...")
    if (end["calls"], end["checks"]) != (len(calls), sum(_sound(c) for c in checks if c["level"] == "visible")):
        bad.append("not every call and check that began is in the log")
    limits, staff = spec["settings"], _staff(spec["setup_args"], "root")
    for c in calls:
        if not any(re.fullmatch(name, c["agent"]) and does in (None, (c["role"], c["kind"], c["model"]))
                   for name, does in staff):
            bad.append(f"call {c['call']}: the setup has no such agent, or not with this role and model")
        if c["max_input"] + c["max_output"] > sheet[c["model"]]["context"]:
            bad.append(f"call {c['call']}: more than the model can read")
        if not limits["min_output"] <= c["max_output"] <= limits["max_output"]:
            bad.append(f"call {c['call']}: `max_output` is outside the settings")
        price = {k: Fraction(sheet[c["model"]][k]) * UNIT / 10**6 for k in COLUMNS}
        dearest = max(price[k] for k in COLUMNS[:3])
        if c["hold"] != c["max_input"] * dearest + c["max_output"] * price["output"]:
            bad.append(f"call {c['call']}: wrong hold")
        if c["cost"] != (c["hold"] if c["estimated"] else sum(price[k] * c[k] for k in COLUMNS)):
            bad.append(f"call {c['call']}: wrong cost")
        if c["estimated"] and any(c[k] for k in COLUMNS):
            bad.append(f"call {c['call']}: charged at its hold, though its tokens are known")
        if _breach(c):
            bad.append(f"call {c['call']}: more tokens than its limits allow, or none")
    rate = Fraction(spec["settings"]["check_usd_per_second"]) * UNIT
    if events[0]["check_limit_s"] != CHECK_LIMIT_S[end["domain"]]:
        bad.append("`check_limit_s` is not that of the domain")
    whole = int(rate * Fraction(str(events[0]["check_limit_s"])))
    for c in checks:
        if c["hold"] != (whole if c["level"] == "visible" else 0):
            bad.append(f"check at {c['t0']}: wrong hold")
        if c["level"] == "visible" and not any(re.fullmatch(name, c["by"]) for name, _ in staff):
            bad.append(f"check at {c['t0']}: the setup has no agent {c['by']}")
        if c["ok"] != c["why"].startswith("ok"):
            bad.append(f"check at {c['t0']}: the verdict is not what the reason says")
        due = min(c["hold"], int(rate * Fraction(str(c["seconds"]))))
        if c["cost"] != (0 if c["level"] == "final" or c["why"].startswith("fault") else due):
            bad.append(f"check at {c['t0']}: wrong cost")
    bad += [f"{c['e']} at {c['t0']}: cost above its hold" for c in calls + checks if c["cost"] > c["hold"]]
    times = [e["t"] for e in events if e["e"] != "result"]  # there `t` says when the piece was first called ok
    if times != sorted(times) or any(not c["t0"] <= c["t1"] == c["t"] for c in calls + checks):
        bad.append("the times do not fit together")
    if any(abs(c["seconds"] - c["t1"] + c["t0"]) > 0.1 for c in checks):
        bad.append("a check took another time than it says")
    if sum(c["cost"] for c in calls + checks) != end["spent"]:
        bad.append("the costs do not add up to `spent`")
    if end["spent"] > Fraction(spec["budget_usd"]) * UNIT:
        bad.append("spent more than the budget")
    for name, cap in _caps(spec["setup_args"], "root", int(Fraction(spec["budget_usd"]) * UNIT)).items():
        own = [c for c in calls + checks if f"{c.get('agent') or c.get('by')}/".startswith(f"{name}/")]
        if _most_open(own) > cap:
            bad.append(f"{name} spent, with what was on hold, more than its cap")
    if any(sum(c[k] for c in calls if not c["estimated"]) != end["usage"][k] for k in COLUMNS):
        bad.append("the tokens do not add up to `usage`")

    visible = [c for c in checks if c["level"] == "visible"]
    if _most_at_once(calls + visible) > spec["settings"]["max_parallel"]:
        bad.append("more calls and checks at once than max_parallel")
    finals = [c for c in checks if c["level"] == "final" and _sound(c)]
    last = next((e["pieces"] for e in reversed(events) if e["e"] == "propose" and e["ctx"] == "root"), {})
    answers = [{n: sha for n, (sha, _) in c["pieces"].items()} for c in finals]
    if any(a in answers[:i] for i, a in enumerate(answers)):
        bad.append("two final checks of one answer")
    judged = [c for c, a in zip(finals, answers) if a == last]
    if not judged or (end["status"] == "finished") != (judged[0]["ok"] and end["stop"] != "setup_error"):
        bad.append("the status is not what the final check of the last answer says")
    elif end["steps_standing"] != len(set(judged[0]["matched"].values())):
        bad.append("`steps_standing` is not what the final check of the last answer says")
    if end["ceiling"] != any(c["ok"] for c in finals):
        bad.append("`ceiling` is not what the final checks say")
    if end["unspent_refused"] != (no_money[-1]["left"] if no_money else 0):
        bad.append("`unspent_refused` is not what the last refusal says")
    ended = next((i for i, e in enumerate(events) if e["e"] == "check" and e["level"] == "final"), len(events) - 1)
    if not max(e["t"] for e in events[:ended]) <= end["wall_s"] <= events[ended].get("t0", events[ended]["t"]):
        bad.append("`wall_s` does not lie between the last work and the first final check")
    broke = any(n["kind"] == "setup_error" for n in notes)
    shown = {"setup_error": broke, "done": any(c["ok"] for c in visible if c["goal"] == "*"), "money": bool(no_money),
             "length": len(no_money) < len(refused), "time": end["wall_s"] >= spec["settings"]["wall_limit_s"], "gave_up": not refused}
    if not shown.get(end["stop"]) or broke != (end["stop"] == "setup_error"):
        bad.append("`stop` is not what the log shows")

    texts = log.parent.parent / "texts"
    shas = {c[k] for c in calls for k in ("prompt_sha", "reply_sha")} | {e["sha"] for e in events if e["e"] == "result"}
    shas |= {sha for c in checks for sha, _ in c["pieces"].values()}
    shas |= {sha for e in events if e["e"] == "propose" for sha in e["pieces"].values()}
    for sha in sorted(shas):
        if not (texts / sha).is_file():
            bad.append(f"text {sha[:12]} is missing")
        elif hashlib.sha256((texts / sha).read_bytes()).hexdigest() != sha:
            bad.append(f"text {sha[:12]} was changed")
    return bad or _unwritten(events, texts) + _results(events, judged[0])


def _sound(check: dict) -> bool:
    return not check["why"].startswith("fault")


def _staff(args: dict, ctx: str) -> list[tuple[str, tuple | None]]:
    """The agents of a setup: what their names look like, and their role, kind of call and model. None: anything."""
    if args["kind"] == "single":
        return [(f"{ctx}/solver", ("solver", "solve", args["model"]))]
    if args["kind"] == "manager":
        return [(f"{ctx}/boss", ("manager", "plan", args["manager_model"])),
                (rf"{ctx}/r\d+-\w+/worker", ("worker", "solve", args["worker_model"]))]
    if args["kind"] == "best_of":
        return [(f"{ctx}/picker", ("picker", "pick", args["pick_model"])),
                *(agent for i in range(args["k"]) for agent in _staff(args["inner"], f"{ctx}/try{i + 1}"))]
    return [(f"{ctx}/.*", None)]                            # a setup from elsewhere


def _caps(args: dict, ctx: str, cap: int) -> dict[str, int]:
    """What the run may spend, and each separate try in it."""
    share = int(cap * (1 - Fraction(args["pick_reserve"])) // args["k"]) if args["kind"] == "best_of" else 0
    tries = [_caps(args["inner"], f"{ctx}/try{i + 1}", share) for i in range(args["k"])] if share else []
    return {ctx: cap, **{name: c for t in tries for name, c in t.items()}}


def _most_open(work: list[dict]) -> int:
    """The most that was spent and on hold together. Money is held before `t0` and settled at `t1`."""
    now = most = 0
    for _, _, step in sorted(x for w in work for x in ((w["t0"], 1, w["hold"]), (w["t1"], 0, w["cost"] - w["hold"]))):
        now += step                 # at the same moment, an end comes before a start
        most = max(most, now)
    return most


def _unwritten(events: list[dict], texts: Path) -> list[str]:
    """Every piece that is checked or proposed must stand, as it is, in a reply that an agent gave before."""
    def read(sha: str) -> str:
        return (texts / sha).read_bytes().decode(errors="surrogatepass")

    replies, written, bad = [], set(), []
    for e in events:
        if e["e"] == "call" and e["stop"] != "error":
            replies.append(read(e["reply_sha"]))
        for name, sha in (e["pieces"].items() if e["e"] in ("check", "propose") else ()):
            piece = (name, sha if e["e"] == "propose" else sha[0])
            if piece in written:
                continue
            text = read(piece[1])
            block = re.compile(rf"^=== piece {re.escape(name)}(?: after [\w,]+)? ===[^\S\n]*\n"
                               + (re.escape(text) + r"\n" if text else r"\n?") + "=== end ===", re.M)
            if any(map(block.search, reversed(replies))):
                written.add(piece)
            else:
                bad.append(f"line {e['n']}: no agent had written this {name}")
    return bad


def _results(events: list[dict], final: dict) -> list[str]:
    """The `result` lines must be what the visible checks and the final one of the last answer say."""
    first = {}
    for c in events:
        if c["e"] == "check" and c["level"] == "visible" and _sound(c):
            for name, (sha, status) in c["pieces"].items():
                if status == "ok" if c["goal"] == "*" else c["ok"]:
                    first.setdefault((name, sha), (c["by"], c["t"]))
    said = {(e["piece"], e["sha"]): (e["by"], e["t"], e["in_final"], e["used_in_final"])
            for e in events if e["e"] == "result"}
    last = {(name, sha) for name, (sha, _) in final["pieces"].items()}
    due = {p: (*seen, p in last, p in last and p[0] in final["used"]) for p, seen in first.items()}
    return [] if said == due and len(said) == sum(e["e"] == "result" for e in events) else [
        "the `result` lines are not what the checks say"]


def _breach(call: dict) -> bool:
    used = [call[k] for k in COLUMNS]
    free = (not call["estimated"] and call["stop"] != "error"           # nothing is read or said for nothing
            and (not sum(used[:3]) or not call["output"] and call["reply_sha"] != NO_TEXT))
    return (any(type(v) is not int or v < 0 for v in used) or sum(used[:3]) > call["max_input"]
            or call["output"] > call["max_output"] or free)


def _shows(stop: str, calls: list[dict], checks: list[dict], notes: list[dict]) -> bool:
    if stop.startswith("our side broke"):
        return any(n["kind"] == "fault" for n in notes)
    if stop.startswith("meter breach"):
        return any(_breach(c) for c in calls)
    if stop.startswith("provider error"):
        errors = Counter((c["agent"], c["prompt_sha"], c["turn"]) for c in calls if c["stop"] == "error")
        return any(n >= 3 for n in errors.values())
    if stop.startswith("check broke"):
        faults = Counter((c["by"], c["goal"], c["level"], str(c["pieces"])) for c in checks
                         if c["why"].startswith("fault"))
        return any(n >= 2 for n in faults.values())
    return False


def _most_at_once(work: list[dict]) -> int:
    now = most = 0
    for _, step in sorted(x for w in work if w["t1"] > w["t0"] for x in ((w["t0"], 1), (w["t1"], -1))):
        now += step                 # at the same moment, an end comes before a start
        most = max(most, now)
    return most


def audit_experiment(folder: Path, choose=None) -> list[str]:
    """Problems in the runs, runs that are missing, and runs done more often than they may be. `choose`: what placed
    the extra runs; None = score.next_rung."""
    folder = Path(folder)
    exp = json.loads((folder / "experiment.json").read_text())
    prices = Path(exp["prices"])
    results = [json.loads(line) for line in (folder / "results.jsonl").read_text().splitlines()]
    seen = Counter(r["run_id"] for r in results)
    bad = [f"{run_id}: {n} results" for run_id, n in seen.items() if n > 1]
    versions, plans, tasks, attempts = set(), set(), {}, {}
    for r in results:
        name, log = f"{r['setup']}__{r['budget_usd']}__{r['task_id']}", folder / "logs" / f"{r['run_id']}.jsonl"
        attempts.setdefault(name, []).append((r["run_id"], r["status"]))
        problems = audit_run(log, prices)
        try:
            lines = log.read_text().splitlines()
            start, end = json.loads(lines[0]), json.loads(lines[-1])
            spec = start["spec"]
            if {k: v for k, v in end.items() if k not in ("n", "t", "e", "calls", "checks")} != r:
                problems.append("the result is not the one in the log")
            if (spec["settings"] != exp["settings"] or spec["setup_args"] != exp["setups"].get(r["setup"])
                    or r["budget_usd"] not in exp["budgets_usd"]):
                problems.append("not a run of this experiment")
            drawn = hashlib.sha256(f"{exp['seed']}/{r['run_id']}".encode()).digest()[:8]
            if spec["seed"] != int.from_bytes(drawn, "big"):
                problems.append("not the seed that this experiment gives it")
            if r["task_id"] not in tasks:
                tasks[r["task_id"]] = _task_sha(exp["ladders"], r["task_id"])
            if start["task_sha"] != tasks[r["task_id"]]:
                problems.append("not the task as it was made")
            versions.add(start["code_sha"])
            plans.add(spec["experiment"])
        except (OSError, ValueError, LookupError, TypeError, AttributeError):
            problems = problems or ["no complete log"]
        bad += [f"{r['run_id']}: {p}" for p in problems]
    if len(versions) > 1:
        bad.append(f"the runs were made with {len(versions)} versions of our code")
    if plans != {_files_sha(folder / "experiment.json", exp)}:
        bad.append("the experiment, or the prices, ladders or profiles it names, are not what the runs were made with")
    for name, runs in attempts.items():
        ids, status = zip(*runs)
        if (ids != tuple(name + a for a in ATTEMPTS[:len(ids)]) or set(status[:-1]) - {"void"}
                or status[-1] == "void" and len(ids) < len(ATTEMPTS)):
            bad.append(f"{name}: its runs are {', '.join(status)}; only a void run is done again, at most twice")
    for log in sorted((folder / "logs").glob("*.jsonl")):
        if log.stem not in seen:
            bad.append(f"{log.stem}: a log without a result; run the experiment again to complete it")
    for log in sorted((folder / "stopped").glob("*.jsonl")):
        if '"e": "end"' in log.read_text().rpartition("\n{")[2]:             # the last line
            bad.append(f"{log.stem}: done again, although it had ended; the old log is in `stopped`")
    return bad + _missing(exp, results, choose)


def _files_sha(path: Path, exp: dict) -> str | None:
    """The hash that each run notes of the experiment file and the files it names."""
    files = [path, exp["prices"], *exp["ladders"], *(v for k, v in exp["client"].items() if k == "profiles")]
    try:
        shas = [hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files]
    except OSError:
        return None
    return hashlib.sha256("".join(shas).encode()).hexdigest()


def _task_sha(ladders: list[str], task_id: str) -> str | None:
    """The hash of a task's file, if that is still the one noted when the task was made."""
    for folder in (Path("tasks") / Path(ladder).stem for ladder in ladders):
        try:
            made = {t["id"]: t["sha"] for t in json.loads((folder / "made.json").read_text())["tasks"]}
            if made.get(task_id) == hashlib.sha256((folder / f"{task_id}.json").read_bytes()).hexdigest():
                return made[task_id]
        except (OSError, ValueError, KeyError):
            pass
    return None


def _missing(exp: dict, results: list[dict], choose) -> list[str]:
    """Every setup, ladder and budget must have the tasks that the experiment asks for: those due on each rung, and the
    extra ones on the rungs that `choose` picks from the results before them."""
    if choose is None and exp["extra_runs"]:
        from orchbench.score import next_rung as choose
    bad = []
    for path, budget, setup in product(exp["ladders"], exp["budgets_usd"], exp["setups"]):
        ladder = json.loads(Path(path).read_text())
        kind = f"{ladder['domain']}-{ladder['kind']}"
        status = {r["task_id"]: r["status"] for r in results       # of the last attempt
                  if (r["setup"], r["budget_usd"], f"{r['domain']}-{r['kind']}") == (setup, budget, kind)}
        rungs = [rung["nodes"] for rung in ladder["rungs"]]
        used = [max(exp["min_runs"], exp["cost_runs"] if s in exp["cost_steps"] else 0) for s in rungs]
        if len(status) != sum(used) + exp["extra_runs"]:
            bad.append(f"{setup} on {kind} at ${budget}: {len(status)} tasks, not {sum(used) + exp['extra_runs']}; "
                       f"run the experiment again to complete it")
            continue
        due, wins, runs, left = set(), [0] * len(rungs), [0] * len(rungs), exp["extra_runs"]
        batch = [(rung, i) for rung, n in enumerate(used) for i in range(n)]
        while batch:
            for rung, i in batch:
                due.add(task := f"{kind}-{rungs[rung]:03d}-{i:04d}")
                runs[rung] += status.get(task, "void") != "void"
                wins[rung] += status.get(task) == "finished"
            batch = []
            if left and due <= status.keys():
                rung, size = int(choose(rungs, wins, runs)), min(exp["batch"], left)
                batch = [(rung, used[rung] + i) for i in range(size)]
                used[rung] += size
                left -= size
        if due != status.keys():
            bad.append(f"{setup} on {kind} at ${budget}: not the tasks the experiment asks for")
    return bad
