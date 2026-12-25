"""The practice worlds (configs/practice-worlds.json) as recorded, scored run folders.

In each world we planted a pattern, by changing what the simulated agents can do. Study C of practice.py plays the
worlds in memory; here each becomes an ordinary experiment on the loose toy ladder, `runs/world-<slug>`."""
import json
from pathlib import Path

from orchbench import report, run, score
from orchbench.money import PriceSheet
from orchbench.store import write_bytes

WORLDS = Path("configs/practice-worlds.json")
LADDER = Path("ladders/toy-loose.json")
BUILD = Path("build/worlds")


def chosen(only: str | None = None) -> dict[str, dict]:
    """Slug -> world, its changes merged into the base as study C does; `changed` keeps its own profile entries."""
    file, out = json.loads(WORLDS.read_text()), {}
    base = file["base"]
    for name, change in file["worlds"].items():
        out[name.lower().replace(" ", "-")] = base | change | {
            "name": name[0].upper() + name[1:], "changed": change["profile"],
            "profile": base["profile"] | change["profile"], "setups": base["setups"] | change.get("setups", {})}
    if only is None:
        return out
    if only not in out:
        raise ValueError(f"no world {only!r}; there are {', '.join(out)}")
    return {only: out[only]}


def write_json(path: Path, data) -> Path:
    write_bytes(path, json.dumps(data, indent=1).encode())
    return path


def write_experiment(slug: str, world: dict, min_runs: int, extra_runs: int) -> Path:
    """The experiment file of a world, with its ladder and its agents' profiles beside it."""
    # named after its domain and kind, as every ladder: worlds of one domain share their tasks
    ladder = write_json(BUILD / f"{world['domain']}-loose.json",
                        json.loads(LADDER.read_text()) | {"domain": world["domain"]})
    profiles = write_json(BUILD / f"world-{slug}-profiles.json",
                          dict.fromkeys(PriceSheet(world["prices"]).models, world["profile"]))
    return write_json(BUILD / f"world-{slug}.json", {
        "name": f"world-{slug}", "purpose": "ranking", "seed": world["seed"], "prices": world["prices"],
        "ladders": [str(ladder)], "budgets_usd": [world["budget_usd"]], "main_budget_usd": world["budget_usd"],
        "min_runs": min_runs, "extra_runs": extra_runs, "batch": 5, "cost_steps": [], "cost_runs": 0,
        "baselines": ["single", "best_of_3"], "settings": world["settings"],
        "client": {"kind": "sim", "profiles": str(profiles)}, "setups": world["setups"]})


def about(slug: str, world: dict) -> dict:
    """What the page must know of a world beyond its runs and scores."""
    return {"id": f"world-{slug}", "note": world.get("note"),
            **{k: world[k] for k in ("name", "expect", "profile", "changed", "budget_usd", "domain")}}


def record(only: str | None = None, jobs: int = 1, min_runs: int = 5, extra_runs: int = 40) -> list[Path]:
    """Runs what is not done yet of every world, or of the one whose slug is `only`, and scores it. Returns the run
    folders."""
    folders = []
    for slug, world in chosen(only).items():
        folder = run.run_experiment(write_experiment(slug, world, min_runs, extra_runs), jobs)
        report.write(folder, score.score_experiment(folder))
        write_json(folder / "world.json", about(slug, world))
        folders.append(folder)
    return folders
