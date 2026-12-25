"""The practice worlds as recorded run folders."""
import json
from pathlib import Path

import pytest
from toy_run import HERE

from orchbench import store, worlds
from orchbench.__main__ import main
from orchbench.config import load_experiment, load_ladder

CONFIG = json.loads((HERE / "configs" / "practice-worlds.json").read_text())
TINY = {"min_runs": 1, "extra_runs": 0}
RUNGS = [3, 4, 6, 9, 13, 19, 28, 40]


def enter(folder, monkeypatch):
    """Makes `folder` a working folder with our input files and no runs."""
    folder.mkdir(exist_ok=True)
    for name in ("configs", "ladders", "prices"):
        (folder / name).symlink_to(HERE / name)
    monkeypatch.chdir(folder)
    store.load_task.cache_clear()


@pytest.fixture
def lab(tmp_path, monkeypatch):
    enter(tmp_path / "lab", monkeypatch)


def test_every_world_becomes_an_experiment(lab):
    slugs = worlds.chosen()
    assert list(slugs) == ["plain", "long-conversations-tire", "agents-get-stuck", "shared-blind-spots",
                           "hard-to-choose", "slips-add-up"]
    made = {slug: load_experiment(worlds.write_experiment(slug, world, **TINY)) for slug, world in slugs.items()}
    for (slug, exp), change in zip(made.items(), CONFIG["worlds"].values()):
        world = CONFIG["base"] | change
        assert (exp.name, exp.purpose, exp.seed, exp.prices) == (f"world-{slug}", "ranking", 2, world["prices"])
        assert exp.budgets_usd == [exp.main_budget_usd] == [world["budget_usd"]]
        assert exp.setups == CONFIG["base"]["setups"] | change.get("setups", {})
        assert exp.baselines == ["single", "best_of_3"] and exp.settings.reveal == "hidden"
        assert vars(exp.settings) == world["settings"]
        assert (exp.min_runs, exp.extra_runs) == (1, 0)
        ladder, = map(load_ladder, exp.ladders)
        assert (ladder.domain, ladder.kind) == (world["domain"], "loose")
        assert [k.nodes for k in ladder.rungs] == RUNGS
        profiles = json.loads(Path(exp.client["profiles"]).read_text())
        assert profiles.keys() == json.loads(Path(exp.prices).read_text())["models"].keys()
        assert all(p == CONFIG["base"]["profile"] | change["profile"] for p in profiles.values())
    tired = made["long-conversations-tire"].setups
    assert tired["single"]["fresh_after"] is None and tired["single_clears_memory"]["fresh_after"] == 4
    stuck = json.loads(Path(made["agents-get-stuck"].client["profiles"]).read_text())
    assert all((p["stuck"], p["skill"]) == (0.15, 3.4) for p in stuck.values())


def test_a_world_is_recorded_scored_and_described(lab):
    folder, = worlds.record("plain", **TINY)
    assert folder == Path("runs/world-plain")
    results = (folder / "results.jsonl").read_text().splitlines()
    assert len(results) == len(list((folder / "logs").glob("*.jsonl"))) == 3 * len(RUNGS)
    scores = json.loads((folder / "scores.json").read_text())
    assert scores["name"] == "world-plain" and not scores["unfinished"] and not scores["voids"]
    assert (folder / "report.md").read_text()
    plain = CONFIG["worlds"]["plain"]
    assert json.loads((folder / "world.json").read_text()) == {
        "id": "world-plain", "name": "Plain", "note": plain["note"], "expect": plain["expect"],
        "profile": CONFIG["base"]["profile"], "changed": {}, "budget_usd": "0.40", "domain": "toy"}


def test_a_world_with_changes_and_no_note_says_so(lab):
    told = worlds.about("agents-get-stuck", worlds.chosen("agents-get-stuck")["agents-get-stuck"])
    assert (told["name"], told["note"], told["changed"]) == ("Agents get stuck", None, {"stuck": 0.15})
    assert told["profile"] == CONFIG["base"]["profile"] | {"stuck": 0.15} and told["budget_usd"] == "1.00"


def test_recording_twice_gives_the_same_results(tmp_path, monkeypatch):
    """No field is left out: `wall_s`, the only time in a result, is on the simulated clock."""
    texts = []
    for name, jobs in (("one", 1), ("two", 2)):
        enter(tmp_path / name, monkeypatch)
        folder, = worlds.record("hard-to-choose", jobs, **TINY)
        texts.append((folder / "results.jsonl").read_text())
    assert texts[0] == texts[1] and texts[0].count("\n") == 3 * len(RUNGS)
    assert '"task_id": "toy-quiet-loose-003-0000"' in texts[0]


def test_only_names_a_world_and_an_unknown_name_fails_plainly(lab, capsys):
    assert main(["worlds", "--only", "plain", "--min-runs", "1", "--extra-runs", "0"]) == 0
    assert "world-plain: 24 runs" in capsys.readouterr().out
    assert [p.name for p in Path("runs").iterdir()] == ["world-plain"]
    with pytest.raises(ValueError, match="no world 'plane'.*plain, long-conversations-tire"):
        worlds.record("plane")
    with pytest.raises(SystemExit) as stop:
        main(["worlds", "--only", "plane"])
    assert stop.value.code == 2 and "no world 'plane'" in capsys.readouterr().err
    assert [p.name for p in Path("runs").iterdir()] == ["world-plain"]
