"""python3 -m orchbench <command>. Run it from orchestration-bench/."""
import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="orchbench")
    commands = parser.add_subparsers(dest="command", required=True)
    c = commands.add_parser("make-tasks", help="make the tasks of a ladder")
    c.add_argument("ladder", type=Path)
    c.add_argument("--count", type=int, required=True, help="tasks per rung")
    c = commands.add_parser("run", help="run an experiment, or what is left of it")
    c.add_argument("experiment", type=Path)
    c.add_argument("--jobs", type=int, default=1)
    c = commands.add_parser("audit", help="check the logs of an experiment")
    c.add_argument("folder", type=Path)
    c.add_argument("--again", action="store_true", help="also do simulated runs, or the final checks of real ones, once more; slow for Lean")
    c = commands.add_parser("score", help="audit, score and write the report")
    c.add_argument("folder", type=Path)
    c = commands.add_parser("attack", help="attack our own checkers")
    c.add_argument("--area", choices=["code", "lean", "meter"], help="only this one; without it, all three")
    c = commands.add_parser("practice", help="test the scoring with simulated agents")
    c.add_argument("--quick", action="store_true")
    c = commands.add_parser("viewer", help="export scored run folders as the race page, a set for each")
    c.add_argument("folder", type=Path, nargs="+")
    c.add_argument("--out", type=Path, required=True, help="the folder to write the page and its data to")
    c = commands.add_parser("worlds", help="record and score the practice worlds, each as a run folder")
    c.add_argument("--only", metavar="WORLD", help="only this one, for example long-conversations-tire")
    c.add_argument("--jobs", type=int, default=1)
    c.add_argument("--min-runs", type=int, default=5, help="runs of each setup on every rung")
    c.add_argument("--extra-runs", type=int, default=40, help="runs of each setup added where they tell most")
    a = parser.parse_args(argv)

    if a.command == "make-tasks":
        from orchbench.store import make_ladder
        print(make_ladder(a.ladder, a.count))
    elif a.command == "run":
        from orchbench.run import run_experiment
        folder = run_experiment(a.experiment, a.jobs)
        print_counts(folder)
        print(folder)
    elif a.command == "audit":
        from orchbench.audit import audit_experiment
        problems = audit_experiment(a.folder)
        if a.again:
            from orchbench.run import check_again
            problems += check_again(a.folder)
        print("\n".join(problems) or "audit clean")
        print_voids(a.folder)
        return 1 if problems else 0
    elif a.command == "score":
        from orchbench import report, score
        print(report.write(a.folder, score.score_experiment(a.folder)))
    elif a.command == "attack":
        from orchbench.attack.table import main as attack
        return attack(a.area)
    elif a.command == "practice":
        from orchbench.practice import main as practice
        return practice(a.quick)
    elif a.command == "viewer":
        from orchbench.viewer import export
        wrote = export(a.folder, a.out)
        for name, one in wrote["sets"].items():
            print(f"{name}: {one['runs']} runs, {one['files']} files, {one['bytes']} bytes")
        for name, size in wrote["large"].items():
            print(f"large: {name}, {size} bytes")
        print(f"{wrote['runs']} runs, {wrote['files']} files, {wrote['bytes']} bytes in {a.out}")
    elif a.command == "worlds":
        from orchbench import worlds
        try:
            slugs = worlds.chosen(a.only)
        except ValueError as e:
            parser.error(str(e))
        for slug in slugs:
            began = time.monotonic()
            folder, = worlds.record(slug, a.jobs, a.min_runs, a.extra_runs)
            print(f"{folder.name}: {len(results(folder))} runs, {time.monotonic() - began:.0f} s", flush=True)
            print_voids(folder)
    return 0


def results(folder: Path) -> list[dict]:
    return [json.loads(line) for line in (folder / "results.jsonl").read_text().splitlines()]


def print_counts(folder: Path) -> None:
    """Finished runs out of all, per rung. Raw counts only: `score` does the comparing."""
    done, runs = Counter(), Counter()
    for r in results(folder):
        if r["status"] != "void":
            cell = (r["domain"], r["kind"], r["budget_usd"], r["setup"], r["steps"])
            runs[cell] += 1
            done[cell] += r["status"] == "finished"
    for row in dict.fromkeys(cell[:4] for cell in runs):
        rungs = sorted(cell[4] for cell in runs if cell[:4] == row)
        print(f"{row[0]}-{row[1]} ${row[2]} {row[3]}:", "  ".join(f"{s}: {done[*row, s]}/{runs[*row, s]}" for s in rungs))
    print_voids(folder)


def print_voids(folder: Path) -> None:
    for (setup, steps, why), n in Counter((r["setup"], r["steps"], r["stop"]) for r in results(folder)
                                          if r["status"] == "void").items():
        print(f"void: {n} of {setup} at {steps} steps: {why}")
    if cut := len(list((folder / "stopped").glob("*"))):
        print(f"stopped: {cut} runs were cut off and done again")


if __name__ == "__main__":
    sys.exit(main())
