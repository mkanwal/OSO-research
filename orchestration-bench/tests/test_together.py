"""All parts together, with nothing replaced: experiments with simulated agents through the real command line."""
import json
from pathlib import Path

import pytest
from toy_run import HERE

from orchbench import store
from orchbench.__main__ import main
from orchbench.config import differences, load_experiment

SMOKE = json.loads((HERE / "configs" / "smoke-all.json").read_text())


@pytest.fixture
def bench(tmp_path, monkeypatch):
    """An empty working folder that sees our own configs, ladders and prices."""
    monkeypatch.chdir(tmp_path)
    for name in ("configs", "ladders", "prices"):
        (tmp_path / name).symlink_to(HERE / name)
    store.load_task.cache_clear()


def test_the_smoke_experiment_keeps_to_what_the_client_decided(bench):
    exp = load_experiment("configs/smoke-all.json")
    assert differences(exp) == [] and {store.load_ladder(p).domain for p in exp.ladders} == {"toy", "code", "lean"}


@pytest.mark.parametrize("domain,reveal", [
    ("toy", "hidden"), ("toy", "given"), ("code", "hidden"), ("code", "given"),
    pytest.param("lean", "hidden", marks=pytest.mark.slow), pytest.param("lean", "given", marks=pytest.mark.slow)])
def test_run_audit_and_score_with_every_setup(bench, capsys, domain, reveal):
    ladders = []
    for kind in ("loose", "tight"):
        ladder = json.loads(Path(f"ladders/{domain}-{kind}.json").read_text())
        ladders.append(f"{domain}-{kind}.json")
        Path(ladders[-1]).write_text(json.dumps({**ladder, "rungs": ladder["rungs"][:1]}))
    exp = {**SMOKE, "name": "together", "ladders": ladders, "budgets_usd": ["0.50"], "cost_steps": [3],
           "min_runs": 1, "cost_runs": 1, "purpose": "ranking" if reveal == "hidden" else "diagnosis",
           "settings": {**SMOKE["settings"], "reveal": reveal}}
    Path("exp.json").write_text(json.dumps(exp))

    assert main(["run", "exp.json"]) == 0
    results = [json.loads(line) for line in Path("runs/together/results.jsonl").read_text().splitlines()]
    assert len(results) == 2 * len(SMOKE["setups"]) and not [r for r in results if r["status"] == "void"]
    assert {r["setup"] for r in results if r["status"] == "finished"} == set(SMOKE["setups"])
    assert main(["audit", "runs/together"]) == 0 and "audit clean" in capsys.readouterr().out
    assert main(["audit", "runs/together", "--again"]) == 0
    assert main(["score", "runs/together"]) == 0
    report = Path("runs/together/report.md").read_text()
    assert all(name in report for name in SMOKE["setups"]) and f"{domain}-tight" in report.replace(" ", "-").lower()
