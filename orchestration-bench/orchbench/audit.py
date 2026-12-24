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
    limits, named = spec["settings"], _models(spec["setup_args"])
    for c in calls:
        if named and c["model"] not in named:
            bad.append(f"call {c['call']}: the setup does not use the model {c['model']}")
        if not limits["min_output"] <= c["max_output"] <= limits["max_output"]:
            bad.append(f"call {c['call']}: `max_output` is outside the settings")
        price = {k: Fraction(sheet[c["model"]][k]) * UNIT / 10**6 for k in COLUMNS}
        dearest = max(price[k] for k in COLUMNS[:3])
        if c["hold"] != c["max_input"] * dearest + c["max_output"] * price["output"]:
            bad.append(f"call {c['call']}: wrong hold")
        if c["cost"] != (c["hold"] if c["estimated"] else sum(price[k] * c[k] for k in COLUMNS)):
            bad.append(f"call {c['call']}: wrong cost")
        if _breach(c):
            bad.append(f"call {c['call']}: more tokens than its limits allow, or none")
    rate = Fraction(spec["settings"]["check_usd_per_second"]) * UNIT
    whole = int(rate * Fraction(str(events[0]["check_limit_s"])))
    for c in checks:
        if c["hold"] != (whole if c["level"] == "visible" else 0):
            bad.append(f"check at {c['t0']}: wrong hold")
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
    if end["unspent_refused"] != (refused[-1]["left"] if refused else 0):
        bad.append("`unspent_refused` is not what the last refusal says")
    ended = next((i for i, e in enumerate(events) if e["e"] == "check" and e["level"] == "final"), len(events) - 1)
    if not max(e["t"] for e in events[:ended]) <= end["wall_s"] <= events[ended].get("t0", events[ended]["t"]):
        bad.append("`wall_s` does not lie between the last work and the first final check")
    broke = any(n["kind"] == "setup_error" for n in notes)
    shown = {"setup_error": broke, "done": any(c["ok"] for c in visible if c["goal"] == "*"), "money": bool(refused),
             "time": end["wall_s"] >= spec["settings"]["wall_limit_s"], "gave_up": not refused}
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
    return bad


def _sound(check: dict) -> bool:
    return not check["why"].startswith("fault")


def _models(args: dict) -> set[str]:
    """Every model that the arguments of a setup name, those of an inner setup included."""
    return {m for k, v in args.items()
            for m in (_models(v) if isinstance(v, dict) else [v] if k.endswith("model") else [])}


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


def audit_experiment(folder: Path) -> list[str]:
    """Problems in the runs, runs that are missing, and runs done more often than they may be."""
    folder = Path(folder)
    exp = json.loads((folder / "experiment.json").read_text())
    prices = Path(exp["prices"])
    results = [json.loads(line) for line in (folder / "results.jsonl").read_text().splitlines()]
    seen = Counter(r["run_id"] for r in results)
    bad = [f"{run_id}: {n} results" for run_id, n in seen.items() if n > 1]
    versions, tasks, attempts = set(), {}, {}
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
        except (OSError, ValueError, LookupError, TypeError, AttributeError):
            problems = problems or ["no complete log"]
        bad += [f"{r['run_id']}: {p}" for p in problems]
    if len(versions) > 1:
        bad.append(f"the runs were made with {len(versions)} versions of our code")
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
    return bad + _missing(exp, results)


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


def _missing(exp: dict, results: list[dict]) -> list[str]:
    """Every setup, ladder and budget must have its full number of tasks, numbered from 0 on each rung."""
    bad = []
    for path, budget, setup in product(exp["ladders"], exp["budgets_usd"], exp["setups"]):
        ladder = json.loads(Path(path).read_text())
        kind = f"{ladder['domain']}-{ladder['kind']}"
        ids = {r["task_id"] for r in results if (r["setup"], r["budget_usd"], f"{r['domain']}-{r['kind']}")
               == (setup, budget, kind)}
        rungs = [rung["nodes"] for rung in ladder["rungs"]]
        least = {s: max(exp["min_runs"], exp["cost_runs"] if s in exp["cost_steps"] else 0) for s in rungs}
        due = sum(least.values()) + exp["extra_runs"]
        have = {s: sum(i.startswith(f"{kind}-{s:03d}-") for i in ids) for s in rungs}
        if len(ids) != due:
            bad.append(f"{setup} on {kind} at ${budget}: {len(ids)} tasks, not {due}; "
                       f"run the experiment again to complete it")
        elif (any(have[s] < least[s] for s in rungs)
              or ids != {f"{kind}-{s:03d}-{i:04d}" for s in rungs for i in range(have[s])}):
            bad.append(f"{setup} on {kind} at ${budget}: not the tasks the experiment asks for")
    return bad
