"""Experiments, their files, the config, the store and the command line."""
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from toy_run import HERE, SINGLE, Client, events, task

from orchbench import config, run, store
from orchbench.__main__ import main
from orchbench.audit import audit_experiment
from orchbench.config import differences, load_experiment, load_ladder, seed_for
from orchbench.toy import Script, ToyDomain
from orchbench.types import Reply, Usage

RUNG = {"width": 9, "fan_in": 3, "coupling": 0, "hardness": 2}
LADDER = {"domain": "toy", "kind": "loose", "seed": 7,
          "rungs": [{"nodes": n, "depth": 2 if n < 5 else 3, **RUNG} for n in (3, 4, 6)]}
BASE = json.loads((HERE / "configs" / "smoke.json").read_text())


@pytest.fixture
def lab(tmp_path, monkeypatch):
    """An empty working folder with one small ladder. Call it with changes to get an experiment file."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ladder.json").write_text(json.dumps(LADDER))
    store.load_task.cache_clear()

    def write(**changes):
        exp = {**BASE, "name": "lab", "prices": str(HERE / "prices" / "sim-2026-12-24.json"),
               "ladders": ["ladder.json"], "budgets_usd": ["0.05"], "main_budget_usd": "0.05", "min_runs": 2,
               "cost_steps": [], "cost_runs": 0, "baselines": ["single"], "setups": {"single": SINGLE}, **changes}
        path = tmp_path / "experiment.json"
        path.write_text(json.dumps(exp))
        return path
    return write


def lines(folder):
    return events(folder / "results.jsonl")


def by_rung(folder):
    return [sum(r["steps"] == s for r in lines(folder)) for s in (3, 4, 6)]


def fewest_wins(steps, wins, runs):
    return min(range(len(steps)), key=lambda i: (wins[i] / runs[i], runs[i]))


def test_every_rung_gets_its_runs_and_the_missing_tasks_are_made(lab):
    folder = run.run_experiment(lab(cost_steps=[4], cost_runs=5, setups={"a": SINGLE, "b": SINGLE}, baselines=["a"]))
    assert folder == run.RUNS / "lab" and by_rung(folder) == [4, 10, 4]
    assert len(list((store.TASKS / "ladder").glob("toy-*.json"))) == 9
    results = lines(folder)
    a, b = ([r for r in results if r["setup"] == s] for s in "ab")
    assert [r["task_id"] for r in a] == [r["task_id"] for r in b] and len({r["task_id"] for r in a}) == 9
    assert [r["spent"] for r in a] != [r["spent"] for r in b]             # two copies of a setup draw differently
    assert audit_experiment(folder) == []


@pytest.mark.parametrize("extra,batch", [(7, 3), (4, 2), (2, 5)])
def test_choose_gets_exactly_the_extra_runs_whatever_the_jobs_and_after_a_stop(lab, extra, batch):
    asked = []
    def choose(steps, wins, runs):
        asked.append((tuple(steps), tuple(wins), tuple(runs)))
        return fewest_wins(steps, wins, runs)
    more = dict(extra_runs=extra, batch=batch, client={"kind": "script", "miss": 0.5, "tokens": 300, "seconds": 5.0},
                budgets_usd=["0.05", "0.03"], main_budget_usd="0.05")
    one = run.run_experiment(lab(name="one", **more), 1, choose)
    results = (one / "results.jsonl").read_text()
    assert len(lines(one)) == 2 * (6 + extra) and {r["status"] for r in lines(one)} == {"finished", "failed"}
    assert all(s == (3, 4, 6) and sum(r) - 6 < extra for s, _, r in asked)

    four = run.run_experiment(lab(name="four", **more), 4, choose)
    assert (four / "results.jsonl").read_text() == results

    text = results.splitlines(keepends=True)
    for cut in (3, len(text) - 3):                                        # stopped while writing a line
        (four / "results.jsonl").write_text("".join(text[:cut]) + text[cut][:40])
        assert run.run_experiment(lab(name="four", **more), 1, choose) == four
        assert sorted((four / "results.jsonl").read_text().splitlines()) == sorted(results.splitlines())
    before = asked[:]
    run.run_experiment(lab(name="four", **more), 1, choose)               # nothing left to do
    assert (four / "results.jsonl").stat().st_size == len(results) and len(asked) > len(before)
    assert audit_experiment(four, choose) == audit_experiment(one, choose) == []
    assert audit_experiment(one, lambda *a: (fewest_wins(*a) + 1) % 3) == [        # this would have put them elsewhere
        f"single on toy-loose at ${b}: not the tasks the experiment asks for" for b in ("0.05", "0.03")]


def breaching(which, times):
    """make_client, but the first `times` runs of the tasks ending in `which` report impossible usage."""
    left = {}
    def make(exp, t, seed):
        if t.id.endswith(which) and left.setdefault(t.id, times):
            left[t.id] -= 1
            return Client(lambda r, n: Reply("", Usage(-5, 0, 0, 1), 1.0))
        return Script(t, 0.0, seed)
    return make


@pytest.mark.parametrize("times", [1, 3])
def test_a_void_run_is_done_again_and_its_folder_is_clean(lab, monkeypatch, capsys, times):
    monkeypatch.setattr(run, "make_client", breaching("003-0001", times))
    seen = []
    def choose(steps, wins, runs):
        seen.append(list(runs))
        return 0
    monkeypatch.setattr("orchbench.score.next_rung", choose)              # for the audit as well
    folder = run.run_experiment(lab(extra_runs=2, batch=2, min_runs=5))
    ids = [r["run_id"] for r in lines(folder) if "003-0001" in r["run_id"]]
    first = "single__0.05__toy-loose-003-0001"
    assert ids == ([first, first + ".r2"] if times == 1 else [first, first + ".r2", first + ".r3"])
    assert [r["status"] for r in lines(folder)].count("void") == times and by_rung(folder) == [7 + times - (times == 3), 5, 5]
    assert seen == [[5 - (times == 3), 5, 5]]                             # a void run is not counted as a run
    assert audit_experiment(folder) == [] and main(["audit", str(folder)]) == 0
    assert "void: %d of single at 3 steps: meter breach" % times in capsys.readouterr().out
    size = (folder / "results.jsonl").stat().st_size
    run.run_experiment(folder.parent.parent / "experiment.json")
    assert (folder / "results.jsonl").stat().st_size == size


def test_logs_left_by_a_stop_are_set_aside_when_the_run_is_done_again(lab, monkeypatch):
    """Attempt 1 was void, attempt 2 was under way when we were stopped, and this time attempt 1 is fine."""
    logs = run.RUNS / "lab" / "logs"
    logs.mkdir(parents=True)
    first = "single__0.05__toy-loose-003-0001"
    for name in (first, first + ".r2"):
        (logs / f"{name}.jsonl").write_text(f"what {name} had spent")
    folder = run.run_experiment(lab())
    assert audit_experiment(folder) == [] and len(list(logs.iterdir())) == 6
    assert sorted(f.read_text() for f in (folder / "stopped").iterdir()) == [
        f"what {first} had spent", f"what {first}.r2 had spent"]


def test_a_complete_log_gives_its_result_and_is_not_run_again(lab, monkeypatch):
    """Stopped after the logs of a void run and of its second attempt, before their results were written."""
    monkeypatch.setattr(run, "make_client", breaching("003-0001", 1))
    folder = run.run_experiment(lab())
    results = (folder / "results.jsonl").read_text()
    kept = [r for r in lines(folder) if "003-0001" not in r["run_id"]]
    (folder / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in kept))
    monkeypatch.setattr(run, "run_one", None)
    run.run_experiment(lab())
    assert sorted((folder / "results.jsonl").read_text().splitlines()) == sorted(results.splitlines())
    assert audit_experiment(folder) == [] and not (folder / "stopped").exists()


def test_the_audit_counts_the_runs_that_were_cut_off(lab, capsys):
    folder = run.run_experiment(lab())
    (folder / "stopped").mkdir()
    (folder / "stopped" / "a.1.jsonl").write_text('{"n": 1, "e": "start"}\n{"n": 2, "e": "call"}\n')
    assert main(["audit", str(folder), "--again"]) == 0
    assert "stopped: 1 runs were cut off" in capsys.readouterr().out


def edit_run(folder, run_id, start=lambda e: None, **end):
    """Changes the log and its result line alike."""
    log = folder / "logs" / f"{run_id}.jsonl"
    log_lines = events(log)
    start(log_lines[0])
    log_lines[-1] |= end
    log.write_text("".join(json.dumps(e) + "\n" for e in log_lines))
    rows = [{**r, **end} if r["run_id"] == run_id else r for r in lines(folder)]
    (folder / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def test_a_run_counted_in_the_wrong_cell_or_left_out_is_caught(lab):
    path = lab(setups={"single": SINGLE, "other": {**SINGLE, "fresh_after": 9}}, cost_steps=[4], cost_runs=3)
    folder = run.run_experiment(path)
    assert audit_experiment(folder) == []
    good = {f: f.read_text() for f in [*folder.glob("*.jsonl"), *folder.glob("logs/*")]}
    gone = "single__0.05__toy-loose-004-0002"

    edit_run(folder, gone, lambda e: e["spec"].update(setup="other"), setup="other")
    assert any("not a run of this experiment" in p for p in audit_experiment(folder))
    for f, text in good.items():
        f.write_text(text)
    edit_run(folder, gone, lambda e: e["spec"]["setup_args"].update(fresh_after=9))
    assert audit_experiment(folder) == [f"{gone}: not a run of this experiment"]
    for f, text in good.items():
        f.write_text(text)
    (folder / "logs" / f"{gone}.jsonl").unlink()
    (folder / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lines(folder) if r["run_id"] != gone))
    assert audit_experiment(folder) == [
        "single on toy-loose at $0.05: 6 tasks, not 7; run the experiment again to complete it"]
    run.run_experiment(path)
    assert audit_experiment(folder) == []


def test_agents_never_see_what_the_task_id_tells(lab, monkeypatch):
    seen = []
    class Spy(Script):
        async def complete(self, r):
            seen.append(r.messages[0].text)
            return await super().complete(r)
    monkeypatch.setattr(run, "make_client", lambda exp, t, seed: Spy(t, 0.0, seed))
    folder = run.run_experiment(lab(setups={"single": SINGLE, "manager": BASE["setups"]["manager"]}))
    assert seen and not any("toy-" in text or "loose" in text for text in seen)
    assert len({text.split("\n")[0] for text in seen}) == len({r["task_id"] for r in lines(folder)}) == 6


def test_a_folder_with_a_void_run_can_be_scored(lab, monkeypatch):
    score = pytest.importorskip("orchbench.score", reason="package 4 is not here yet")
    monkeypatch.setattr(run, "make_client", breaching("003-0001", 1))
    folder = run.run_experiment(lab(min_runs=5, cost_steps=[4], cost_runs=5))
    assert score.score_experiment(folder)


def test_run_works_without_packages_4_to_6(lab):
    path = lab()
    code = ("import sys; sys.modules.update(dict.fromkeys(['orchbench.score', 'orchbench.report', 'orchbench.sim', "
            "'orchbench.practice', 'orchbench.attack.table', 'numpy'])); from orchbench.__main__ import main; "
            f"sys.exit(main(['run', {str(path)!r}, '--jobs', '2']) or main(['audit', 'runs/lab']))")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                          env={**os.environ, "PYTHONPATH": str(HERE)})
    assert done.returncode == 0, done.stderr
    assert "toy-loose $0.05 single: 3: 2/2  4: 2/2  6: 2/2" in done.stdout and "audit clean" in done.stdout


def test_an_experiment_that_is_running_is_not_started_again(lab, monkeypatch):
    path = lab()
    monkeypatch.setattr(run.time, "sleep", lambda s: None)
    with run.alone(run.RUNS / "lab"), pytest.raises(ValueError, match="running already"):
        run.run_experiment(path)
    assert audit_experiment(run.run_experiment(path)) == []


@pytest.mark.parametrize("name", ["profiles.json", "ladder.json"])
def test_what_the_experiment_names_may_not_change_between_its_runs(lab, name):
    path = lab(client={"kind": "sim", "profiles": "profiles.json"})
    Path("profiles.json").write_text((HERE / "configs" / "profiles.json").read_text())
    folder = run.run_experiment(path)
    assert audit_experiment(folder) == [] == run.check_again(folder)
    Path(name).write_text(Path(name).read_text() + " ")
    assert ["prices, ladders or profiles" in p for p in audit_experiment(folder)] == [True]
    (folder / "results.jsonl").write_text("")
    next((folder / "logs").iterdir()).unlink()
    with pytest.raises(ValueError, match="prices, ladders or profiles.*move the folder"):
        run.run_experiment(path)


def test_another_experiment_of_the_same_name_is_refused(lab):
    run.run_experiment(lab())
    with pytest.raises(ValueError, match="another experiment"):
        run.run_experiment(lab(seed=2))


def test_real_models_are_refused_more_than_our_own_boxes_can_serve(lab, monkeypatch):
    monkeypatch.setitem(config.CLIENTS, "real", {})                   # there is none yet
    with pytest.raises(ValueError, match="jobs 1"):
        run.run_experiment(lab(client={"kind": "real"}), jobs=2)
    with pytest.raises(ValueError, match="max_parallel up to 4"):
        run.run_experiment(lab(client={"kind": "real"}, settings={**BASE["settings"], "max_parallel": 5}))
    with pytest.raises(ValueError, match="no client of kind"):
        run.run_experiment(lab(client={"kind": "real"}))

# ---- config ----------------------------------------------------------------------------------


def test_our_own_files_load(monkeypatch):
    monkeypatch.chdir(HERE)
    exp = load_experiment("configs/smoke.json")
    assert differences(exp) == [] and exp.settings.wall_limit_s == 86400
    for name in ("loose", "tight"):
        assert [k.nodes for k in load_ladder(f"ladders/toy-{name}.json").rungs] == [3, 4, 6, 9, 13, 19, 28, 40]


def test_a_missing_or_unknown_key_is_refused(lab):
    good = json.loads(lab().read_text())
    for where in ([], ["settings"], ["setups", "single"]):
        def part(exp):
            for k in where:
                exp = exp[k]
            return exp
        for key in part(good):
            exp = json.loads(json.dumps(good))
            del part(exp)[key]
            with pytest.raises(ValueError):
                load_experiment(_write(exp))
        exp = json.loads(json.dumps(good))
        part(exp)["surprise"] = 1
        with pytest.raises(ValueError, match="surprise"):
            load_experiment(_write(exp))


def _write(exp):
    Path("bad.json").write_text(json.dumps(exp))
    return Path("bad.json")


@pytest.mark.parametrize("change", [
    {"min_runs": "5"}, {"min_runs": 0}, {"purpose": "fun"}, {"main_budget_usd": "9"}, {"budgets_usd": ["0.05", "x"]},
    {"baselines": ["other"]}, {"cost_steps": [5]}, {"name": "a/b"}, {"setups": {"a__b": SINGLE}, "baselines": []},
    {"setups": {"a": {**SINGLE, "model": "unknown"}}, "baselines": []}, {"ladders": ["ladder.json", "ladder.json"]},
    {"settings": {**BASE["settings"], "reveal": "some"}}, {"settings": {**BASE["settings"], "min_output": 5000}},
    {"settings": {**BASE["settings"], "check_usd_per_second": 0}}, {"batch": True},
    {"budgets_usd": ["0.05", "0.050"]}, {"client": {}}, {"client": {"kind": "nope"}}, {"client": {"kind": "sim"}},
    {"client": {"kind": "sim", "profiles": 3}}, {"client": {"kind": "sim", "profiles": "p.json", "typo": 1}},
    {"client": {"kind": "script", "miss": 0.2}}, {"client": {**BASE["client"], "typo": 1}}])
def test_a_bad_value_is_refused(lab, change):
    with pytest.raises(ValueError):
        load_experiment(lab(**change))


def test_differences_from_the_client_are_named(lab):
    best = BASE["setups"]["best_of_3"]
    exp = load_experiment(lab(min_runs=3, setups={"s": SINGLE, "b": best}, baselines=["b"],
                              settings={**BASE["settings"], "reveal": "given", "max_parallel": 8}))
    assert differences(exp) == [
        "reveal is given, decided hidden", "max_parallel is 8, decided 4", "min_runs is 3, decided 5",
        "kinds is ['loose'], decided ['loose', 'tight']", "baselines is ['best_of'], decided ['single', 'best_of']"]
    assert "min_runs" not in str(differences(replace(exp, min_runs=9)))


def test_two_domains_or_two_sizes_of_best_of_are_no_difference(lab):
    lab()
    ladders = []
    for domain in ("toy", "toy-quiet"):
        for kind in ("loose", "tight"):
            ladders.append(f"{domain}-{kind}.json")
            Path(ladders[-1]).write_text(json.dumps({**LADDER, "domain": domain, "kind": kind}))
    best = BASE["setups"]["best_of_3"]
    exp = load_experiment(lab(ladders=ladders, min_runs=5, setups={"single": SINGLE, "b3": best, "b5": {**best, "k": 5}},
                              baselines=["single", "b3", "b5"]))
    assert differences(exp) == []


def test_seeds_are_as_the_plan_says():
    assert seed_for(3, "x") == int.from_bytes(hashlib.sha256(b"3/x").digest()[:8], "big")

# ---- ladders and tasks -----------------------------------------------------------------------


@pytest.mark.parametrize("key", ["fan_in", "coupling", "hardness"])
def test_a_ladder_whose_single_steps_change_is_refused(lab, key):
    rungs = [*LADDER["rungs"][:-1], {**LADDER["rungs"][-1], key: 1}]
    with pytest.raises(ValueError, match="same on every rung"):
        load_ladder(_write({**LADDER, "rungs": rungs}))
    with pytest.raises(ValueError, match="must rise"):
        load_ladder(_write({**LADDER, "rungs": rungs[::-1]}))


def test_a_task_survives_the_disk(tmp_path):
    for t in (task(6), task(9, True, "toy-quiet")):
        assert store.load_task(store.save_task(t, tmp_path)) == t


def test_make_tasks_records_what_it_did_and_what_it_rejected(lab, monkeypatch, capsys):
    lab()
    picky = ToyDomain()
    picky.validate = lambda t: ["odd seed"] if t.seed % 2 else []
    monkeypatch.setattr(store, "get_domain", lambda name: picky)
    assert main(["make-tasks", "ladder.json", "--count", "4"]) == 0
    folder = store.TASKS / "ladder"
    made = json.loads((folder / "made.json").read_text())
    assert made["ladder"]["seed"] == 7 and len(made["tasks"]) == 12
    rejected = [x for t in made["tasks"] for x in t["rejected"]]
    assert rejected and all(x["seed"] % 2 and x["why"] == ["odd seed"] for x in rejected)
    for t in made["tasks"]:
        steps, index = map(int, t["id"].split("-")[-2:])
        assert t["seed"] == seed_for(7, f"loose/{steps}/{index}/{len(t['rejected'])}") and len(t["generator"]) == 64
        assert store.load_task(folder / f"{t['id']}.json").seed == t["seed"]
    before = {f: f.stat().st_mtime_ns for f in folder.iterdir()}
    store.make_ladder(Path("ladder.json"), 4)                         # nothing is made twice
    assert before == {f: f.stat().st_mtime_ns for f in folder.iterdir()}
    Path("ladder.json").write_text(json.dumps({**LADDER, "seed": 8}))
    with pytest.raises(ValueError, match="another version"):
        store.make_ladder(Path("ladder.json"), 1)


def test_a_ladder_nobody_can_fill_says_so(lab, monkeypatch):
    lab()
    never = ToyDomain()
    never.validate = lambda t: ["no good"]
    monkeypatch.setattr(store, "get_domain", lambda name: never)
    with pytest.raises(RuntimeError, match="no good"):
        store.make_ladder(Path("ladder.json"), 1)


def test_tasks_of_an_older_generator_are_not_mixed_with_new_ones(lab, monkeypatch):
    lab()
    store.make_ladder(Path("ladder.json"), 1)
    monkeypatch.setattr(store, "generator_sha", lambda domain: "newer code")
    with pytest.raises(ValueError, match="older code.*move it away"):
        store.make_ladder(Path("ladder.json"), 2)


def test_the_record_shows_the_kinds_of_step_in_a_task(lab, monkeypatch):
    class Shapes(ToyDomain):
        def make(self, *args):
            t = super().make(*args)
            return replace(t, private={**t.private, "shapes": {"acc/1": 2}})
    monkeypatch.setattr(store, "get_domain", lambda name: Shapes())
    lab()
    made = json.loads((store.make_ladder(Path("ladder.json"), 1) / "made.json").read_text())
    assert [t["shapes"] for t in made["tasks"]] == [{"acc/1": 2}] * 3
