"""Checks a run's log on its own: this file recomputes the money and shares no code with money.py."""
import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

COLUMNS = ("fresh_in", "cache_write", "cache_read", "output")
UNIT = 10**12                       # money is counted in 1e-12 dollars


def audit_run(log: Path, prices: Path) -> list[str]:
    """Problems; [] = clean. Of a void run only: the log is complete and shows the cause given in `stop`."""
    try:
        return _problems(Path(log), Path(prices))
    except (OSError, ValueError, KeyError, TypeError) as e:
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
    calls, checks = ([e for e in events if e["e"] == kind] for kind in ("call", "check"))
    if end["status"] == "void":
        return [] if _shows(end["stop"], calls, checks) else [f"the log does not show the cause: {end['stop']}"]

    raw = prices.read_bytes()
    if hashlib.sha256(raw).hexdigest() != events[0]["price_sha"]:
        return ["the price sheet is not the one the run used"]
    sheet = json.loads(raw)["models"]
    bad = []
    if sorted(c["call"] for c in calls) != list(range(1, len(calls) + 1)):
        bad.append("call numbers are not 1, 2, 3, ...")
    for c in calls:
        price = {k: Fraction(sheet[c["model"]][k]) * UNIT / 10**6 for k in COLUMNS}
        dearest = max(price[k] for k in COLUMNS[:3])
        if c["hold"] != c["max_input"] * dearest + c["max_output"] * price["output"]:
            bad.append(f"call {c['call']}: wrong hold")
        if c["cost"] != (c["hold"] if c["estimated"] else sum(price[k] * c[k] for k in COLUMNS)):
            bad.append(f"call {c['call']}: wrong cost")
        if _breach(c):
            bad.append(f"call {c['call']}: more tokens than its limits allow")
    rate = Fraction(spec["settings"]["check_usd_per_second"]) * UNIT
    for c in checks:
        due = min(c["hold"], int(rate * Fraction(str(c["seconds"]))))
        if c["cost"] != (0 if c["level"] == "final" or c["why"].startswith("fault") else due):
            bad.append(f"check at {c['t0']}: wrong cost")
    bad += [f"{c['e']} at {c['t0']}: cost above its hold" for c in calls + checks if c["cost"] > c["hold"]]
    if sum(c["cost"] for c in calls + checks) != end["spent"]:
        bad.append("the costs do not add up to `spent`")
    if end["spent"] > Fraction(spec["budget_usd"]) * UNIT:
        bad.append("spent more than the budget")
    if any(sum(c[k] for c in calls if not c["estimated"]) != end["usage"][k] for k in COLUMNS):
        bad.append("the tokens do not add up to `usage`")

    visible = [c for c in checks if c["level"] == "visible"]
    if _most_at_once(calls + visible) > spec["settings"]["max_parallel"]:
        bad.append("more calls and checks at once than max_parallel")
    finals = [c for c in checks if c["level"] == "final" and not c["why"].startswith("fault")]
    last = next((e["pieces"] for e in reversed(events) if e["e"] == "propose" and e["ctx"] == "root"), {})
    judged = [c for c in finals if {n: sha for n, (sha, _) in c["pieces"].items()} == last]
    if not judged or (end["status"] == "finished") != (judged[0]["ok"] and end["stop"] != "setup_error"):
        bad.append("the status is not what the final check of the last answer says")
    if end["ceiling"] != any(c["ok"] for c in finals):
        bad.append("`ceiling` is not what the final checks say")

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


def _breach(call: dict) -> bool:
    used = [call[k] for k in COLUMNS]
    return (any(type(v) is not int or v < 0 for v in used) or sum(used[:3]) > call["max_input"]
            or call["output"] > call["max_output"])


def _shows(stop: str, calls: list[dict], checks: list[dict]) -> bool:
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
    """Problems in runs that are not void."""
    folder = Path(folder)
    prices = Path(json.loads((folder / "experiment.json").read_text())["prices"])
    results = [json.loads(line) for line in (folder / "results.jsonl").read_text().splitlines()]
    seen = Counter(r["run_id"] for r in results)
    bad = [f"{run_id}: {n} results" for run_id, n in seen.items() if n > 1]
    for r in results:
        log = folder / "logs" / f"{r['run_id']}.jsonl"
        problems = [] if r["status"] == "void" else audit_run(log, prices)
        try:
            end = json.loads(log.read_text().splitlines()[-1])
            if {k: end.get(k) for k in r} != r:
                problems.append("the result is not the one in the log")
        except (OSError, ValueError, IndexError):
            problems = problems or ["no complete log"]
        bad += [f"{r['run_id']}: {p}" for p in problems]
    for log in sorted((folder / "logs").glob("*.jsonl")):
        if log.stem not in seen:
            bad.append(f"{log.stem}: a log without a result; run the experiment again to complete it")
    return bad
