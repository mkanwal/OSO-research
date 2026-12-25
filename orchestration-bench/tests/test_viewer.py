"""The export for the race page: one run's timeline, on toy runs, and the data files of a whole experiment."""
import json
import shutil
from dataclasses import asdict
from fractions import Fraction
from pathlib import Path

import pytest
from toy_run import BEST, HERE, MANAGER, SINGLE, Client, right, run, task, wrong

from orchbench import report, store, viewer
from orchbench.__main__ import main
from orchbench.money import dollars


def made(setup, t, folder, client=None, budget="0.50", **changes):
    """-> (result, log, timeline)"""
    result, log = run(setup, t, client, budget=budget, folder=folder, **changes)
    return result, log, viewer.timeline(log, viewer.nodes_of(t), setup)


def checks(tl):
    return [e for e in tl["ev"] if e[0] == "k"]


def calls(tl):
    return [e for e in tl["ev"] if e[0] == "c"]


def right_at_end(tl, scope):
    state = {}
    for e in checks(tl):
        if e[3] == scope:
            state.update(dict(e[6]))
    return sum(s == 1 for s in state.values())


@pytest.mark.parametrize("setup", [SINGLE, MANAGER, BEST], ids=["single", "manager", "best_of"])
def test_money_steps_and_outcome_match_the_log(tmp_path, setup):
    t = task(6)
    result, log, tl = made(setup, t, tmp_path)
    assert abs(sum(e[4] for e in calls(tl)) - result.spent / 1e12) < 1e-9
    assert abs(tl["spent"] - result.spent / 1e12) < 1e-9 and tl["wall"] == result.wall_s
    assert tl["outcome"] == {("finished", "done"): 0, ("failed", "done"): 1,
                             ("failed", "money"): 2}.get((result.status, result.stop), 3)
    assert tl["standing"] == result.steps_standing
    assert (tl["run"], tl["cap"], tl["status"], tl["stop"]) == ("run", 0.5, result.status, result.stop)
    if setup is not BEST or tl["handed"]:                       # replaying the "k" events gives the same count
        assert right_at_end(tl, scope=(tl["handed"] or [0])[0]) == result.steps_standing


@pytest.mark.parametrize("setup", [SINGLE, MANAGER, BEST], ids=["single", "manager", "best_of"])
def test_events_are_sorted_and_only_changes_are_kept(tmp_path, setup):
    _, _, tl = made(setup, task(9), tmp_path)
    times = [e[1] for e in tl["ev"]]
    assert times == sorted(times)
    now = {}
    for e in checks(tl):
        for node, state in e[6]:
            assert now.get((e[3], node)) != state
            now[e[3], node] = state
    assert now


def test_a_step_that_passes_visible_checks_but_is_wrong_is_state_2(tmp_path):
    t = task(4)
    replies = [wrong(t, "n01", "looks-right"), right(t, "n01", "n02", "n03", "target")]
    _, _, tl = made(SINGLE, t, tmp_path, Client(lambda r, n: replies[n]))
    assert [e[6] for e in checks(tl)][0] == [[0, 2]]
    assert [0, 1] in checks(tl)[1][6] and checks(tl)[-1][4:6] == [True, True]
    assert [e[5] for e in calls(tl)] == [[0], [0, 1, 2, 3]]     # the steps whose pieces each call changed
    assert tl["agents"][calls(tl)[0][3]] == {"id": "root/solver", "role": "solver", "try": None}


def test_worker_calls_point_at_the_step_in_their_name(tmp_path):
    t = task(6)
    _, _, tl = made(MANAGER, t, tmp_path)
    names = [n.name for n in t.nodes]
    targets = {tl["agents"][e[3]]["id"]: e[5] for e in calls(tl)}
    assert targets["root/r1-n02/worker"] == [names.index("n02")]
    assert targets["root/boss"] == []
    assert {a["role"] for a in tl["agents"]} == {"manager", "worker", "ctx"}
    assert (tl["handed"], tl["checker"], tl["fuses"]) == ([], None, [tl["cap"]])


def test_tries_have_their_own_fuse_and_scope(tmp_path):
    t = task(6)
    _, _, tl = made(BEST, t, tmp_path)
    cap = int(dollars("0.50") * (1 - Fraction("0.05")) // 3) / 1e12
    assert tl["fuses"] == [cap] * 3
    assert {e[3] for e in checks(tl)} == {0, 1, 2}
    assert {a["try"] for a in tl["agents"] if a["id"].startswith("root/try")} == {0, 1, 2}
    assert next(a for a in tl["agents"] if a["id"] == "root")["try"] is None


def test_the_handed_in_try_and_the_checkers_try(tmp_path):
    t = task(4)
    good = right(t, *t.reference)
    bad = right(t, "n01", "n02", "n03") + "\n" + wrong(t, "target", "looks-right")

    def say(r, n):
        if r.kind == "pick":
            return ""                                           # the first candidate stands: the wrong one
        return [bad, good, bad][int(r.agent.split("/")[1][3:]) - 1] if n == 0 else ""

    _, _, tl = made(BEST, t, tmp_path, Client(say), budget="2.00")
    assert (tl["handed"], tl["checker"], tl["outcome"]) == ([0, 2], 1, 1)
    last = [e for e in checks(tl) if e[4] and tl["agents"][e[2]]["id"] == "root"]
    assert [e[3] for e in last] == [0, 2]                       # the check of the answer, once for each try


def tries_log(*passing):
    """Tries 1 and 2 gave the same answer, try 3 another, which was handed in. `passing`: whose final check was ok."""
    a, b = {"target": "s1"}, {"target": "s2"}
    log = [{"e": "start", "t": 0, "spec": {"run_id": "hand", "budget_usd": "0.50"}}]
    for name, pieces in (("root/try1", b), ("root/try2", b), ("root/try3", a), ("root", a)):
        log.append({"e": "propose", "t": 1, "ctx": name, "pieces": pieces})
    for name, sha in (("root", "s1"), ("root/try1", "s2"), ("root/try2", "s2")):
        ok = name in passing
        log.append({"e": "check", "t": 2, "by": name, "level": "final", "ok": ok,
                    "pieces": {"target": [sha, "ok" if ok else "wrong"]}, "matched": {"target": "target"} if ok else {}})
    status = "finished" if "root" in passing else "failed"
    return log + [{"e": "end", "t": 2, "status": status, "stop": "done", "spent": 0, "wall_s": 2, "steps_standing": 1}]


@pytest.mark.parametrize("passing, checker", [(("root", "root/try1"), 2), (("root",), 2),
                                              (("root/try1", "root/try2"), 0), ((), None)])
def test_the_checker_agrees_with_an_answer_that_passed(passing, checker):
    """Of an answer handed in that passed, the page must not say that the checker would have picked another."""
    tl = viewer.timeline(tries_log(*passing), [("target", [])], BEST)
    assert (tl["handed"], tl["checker"]) == ([2], checker)


def test_a_run_refused_at_once_is_still_a_timeline(tmp_path):
    _, _, tl = made(SINGLE, task(4), tmp_path, budget="0.0001")
    assert not calls(tl) and tl["outcome"] == 2 and tl["spent"] == 0
    refused = next(e for e in tl["ev"] if e[0] == "r")
    assert tl["agents"][refused[2]]["role"] == "solver" and refused[3] == 0.0001


def test_other_endings_are_outcome_3(tmp_path):
    result, _, tl = made(SINGLE, task(9), tmp_path, wall_limit_s=0.5)
    assert tl["outcome"] == 3 and (tl["status"], tl["stop"]) == (result.status, result.stop) == ("failed", "time")


def test_a_piece_with_no_step_of_its_name_is_unplaced():
    log = [
        {"e": "start", "t": 0, "spec": {"run_id": "hand", "budget_usd": "0.50"}},
        {"e": "check", "t": 1, "by": "root/solver", "level": "visible", "ok": False,
         "pieces": {"zz": ["s1", "ok"], "target": ["s2", "wrong"]}, "matched": {}},
        {"e": "check", "t": 2, "by": "root/solver", "level": "visible", "ok": False,
         "pieces": {"zz": ["s1", "ok"]}, "matched": {}},
        {"e": "end", "t": 2, "status": "failed", "stop": "gave_up", "spent": 0, "wall_s": 2, "steps_standing": 0},
    ]
    tl = viewer.timeline(log, [("target", [])], SINGLE)
    assert tl["unplaced"] == 1 and [e[6] for e in checks(tl)] == [[[0, 3]], []]


def test_a_final_check_of_a_workers_own_answer_changes_no_step():
    """It is of an answer that was never handed in, and comes after the check of the one that was."""
    log = [
        {"e": "start", "t": 0, "spec": {"run_id": "hand", "budget_usd": "0.50"}},
        {"e": "check", "t": 1, "by": "root", "level": "final", "ok": True,
         "pieces": {"target": ["s1", "ok"]}, "matched": {"target": "target"}},
        {"e": "check", "t": 1, "by": "root/r1-target", "level": "final", "ok": False,
         "pieces": {"target": ["s2", "wrong"]}, "matched": {}},
        {"e": "end", "t": 1, "status": "finished", "stop": "done", "spent": 0, "wall_s": 1, "steps_standing": 1},
    ]
    tl = viewer.timeline(log, [("target", [])], MANAGER)
    assert [e[6] for e in checks(tl)] == [[[0, 1]], []] and right_at_end(tl, 0) == 1


def test_nodes_of_a_task_and_of_its_file_agree():
    t = task(4)
    assert viewer.nodes_of(t) == viewer.nodes_of(asdict(t))
    assert viewer.nodes_of(t)[-1] == ("target", ["n01", "n02", "n03"])


# ---- a whole run folder ----------------------------------------------------------------------

THREE = ("single", "manager", "best_of_3")


@pytest.fixture(scope="module")
def experiment(tmp_path_factory):
    """A working folder with one scored experiment: three setups, both toy smoke ladders, two levels each."""
    work = tmp_path_factory.mktemp("viewer")
    for name in ("configs", "ladders", "prices"):
        (work / name).symlink_to(HERE / name)
    exp = json.loads((HERE / "configs" / "smoke-all.json").read_text())
    exp = {**exp, "name": "small", "ladders": ["ladders/smoke-toy-loose.json", "ladders/smoke-toy-tight.json"],
           "budgets_usd": ["0.50"], "cost_steps": [], "setups": {s: exp["setups"][s] for s in THREE}}
    (work / "exp.json").write_text(json.dumps(exp))
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(work)
        store.load_task.cache_clear()
        assert main(["run", "exp.json"]) == 0 and main(["score", "runs/small"]) == 0
    return work


@pytest.fixture
def folder(experiment, tmp_path, monkeypatch):
    """A copy of the run folder that a test may change; the tasks are found from the working folder."""
    monkeypatch.chdir(experiment)
    return Path(shutil.copytree(experiment / "runs" / "small", tmp_path / "small"))


def read_data(path):
    """-> (key, data) of a data file"""
    text = path.read_text()
    assert text.startswith("Race.put(") and text.endswith(");\n")
    return json.loads(f"[{text[len('Race.put('):-3]}]")


def exported(folder, out):
    """-> (index, shards by key)"""
    viewer.export(folder, out, page=out / "no-page")
    data = dict(read_data(p) for p in (out / "data").iterdir())
    return data.pop("index"), data


def lines(folder):
    return [json.loads(line) for line in (folder / "results.jsonl").read_text().splitlines()]


def edit_scores(folder, change):
    scores = json.loads((folder / "scores.json").read_text())
    change(scores)
    (folder / "scores.json").write_text(json.dumps(scores))


def test_export_writes_the_index_and_one_shard_per_cell_and_level(folder, tmp_path):
    out = tmp_path / "out"
    wrote = viewer.export(folder, out, page=tmp_path / "no-page")
    files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    assert files == ["data/index.js"] + [f"data/race-{k}-0.50-{n}.js" for k in ("loose", "tight") for n in (3, 6)]
    assert wrote == {"runs": len(lines(folder)), "files": 5, "bytes": sum((out / f).stat().st_size for f in files)}
    assert [read_data(out / f)[0] for f in files] == ["index"] + [f"{k}|0.50|{n}" for k in ("loose", "tight") for n in (3, 6)]
    index, shards = exported(folder, out)
    assert (index["name"], index["simulated"]) == ("small", True)
    assert index["setups"] == [{"id": "single", "kind": "single"}, {"id": "manager", "kind": "manager"},
                               {"id": "best_of_3", "kind": "best_of"}]
    assert (index["levels"], index["kinds"], index["budgets"]) == ([3, 6], ["loose", "tight"], ["0.50"])
    shard = shards["tight|0.50|6"]["tasks"]["0"]
    assert [n for n, _ in shard["nodes"]][-1] == "target" and set(shard["runs"]) == set(THREE)
    assert shard["runs"]["single"]["run"] == "single__0.50__toy-tight-006-0000" and shard["runs"]["single"]["ev"]


@pytest.mark.parametrize("reveal", ["hidden", "given"])
def test_the_index_says_whether_agents_see_the_steps(folder, tmp_path, reveal):
    exp = json.loads((folder / "experiment.json").read_text())
    exp["settings"]["reveal"] = reveal
    (folder / "experiment.json").write_text(json.dumps(exp))
    index, _ = exported(folder, tmp_path / "out")
    assert index["reveal"] == reveal


def test_times_are_rounded_to_hundredths_and_dollars_to_millionths(folder, tmp_path):
    _, shards = exported(folder, tmp_path / "out")
    for shard in shards.values():
        for t in shard["tasks"].values():
            for tl in t["runs"].values():
                times = [tl["wall"]] + [x for e in tl["ev"] for x in (e[1:3] if e[0] == "c" else e[1:2])]
                money = [tl["cap"], tl["spent"], *tl["fuses"]] + [e[4] for e in tl["ev"] if e[0] == "c"]
                assert all(x == round(x, 2) for x in times) and all(x == round(x, 6) for x in money)


def test_every_run_is_in_the_index_once(folder, tmp_path):
    index, shards = exported(folder, tmp_path / "out")
    results = lines(folder)
    assert len(index["runs"]) == len(results)
    seen = {}
    for setup, kind, budget, level, task_no, outcome, standing, spent, wall in index["runs"]:
        key = f"{index['kinds'][kind]}|{index['budgets'][budget]}|{index['levels'][level]}"
        seen[index["setups"][setup]["id"], key, task_no] = (outcome, standing, spent, wall)
        tl = shards[key]["tasks"][str(task_no)]["runs"][index["setups"][setup]["id"]]
        assert (tl["outcome"], tl["standing"], tl["spent"], tl["wall"]) == (outcome, standing, spent, wall)
    assert len(seen) == len(results)
    for r in results:
        key = f"{r['kind']}|{r['budget_usd']}|{r['steps']}"
        outcome = 0 if r["status"] == "finished" else {"done": 1, "money": 2}.get(r["stop"], 3)
        assert seen[r["setup"], key, int(r["task_id"][-4:])][:2] == (outcome, r["steps_standing"])


def test_races_list_only_tasks_all_three_kinds_ran(folder, tmp_path):
    before, _ = exported(folder, tmp_path / "before")
    assert before["races"]["loose|0.50|3"] == [0, 1, 2, 3, 4]
    results = lines(folder)
    gone = next(r for r in results if (r["setup"], r["task_id"]) == ("manager", "toy-loose-003-0002"))
    (folder / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in results if r != gone))
    (folder / "logs" / f"{gone['run_id']}.jsonl").unlink()
    index, shards = exported(folder, tmp_path / "after")
    assert index["races"] == {**before["races"], "loose|0.50|3": [0, 1, 3, 4]}
    assert set(shards["loose|0.50|3"]["tasks"]["2"]["runs"]) == {"single", "best_of_3"}


def test_scores_are_copied_not_recomputed(folder, tmp_path):
    def change(scores):
        loose = scores["cells"][0]
        loose["setups"]["single"]["wins"] = [1, 2]                  # not what the runs say
        loose["setups"]["manager"]["fit"] = None
        loose["setups"]["manager"]["notes"] = ["organisation and model choice together", "unfinished: 3 of 5 runs done"]
        scores["cells"].append({**loose, "reveal": "given", "setups": {}, "verdicts": {}})     # not how these runs were

    edit_scores(folder, change)
    index, _ = exported(folder, tmp_path / "out")
    cells = json.loads((folder / "scores.json").read_text())["cells"][:2]
    assert list(index["scores"]) == ["loose|0.50", "tight|0.50"]
    for cell, got in zip(cells, index["scores"].values()):
        for s, scored in cell["setups"].items():
            half = scored["fit"] and {**{k: scored["fit"]["half"][k] for k in ("steps", "lo", "hi", "state")},
                                      "middle": report.has_middle(scored["fit"]["half"], cell["steps"])}
            assert got["setups"][s] == {"wins": scored["wins"], "runs": scored["runs"], "half": half}
        assert got["verdicts"] == {s: v["text"] for s, v in cell["verdicts"].items()} and got["verdicts"]
        assert got["notes"] == {s: x["notes"] for s, x in cell["setups"].items()}
    assert index["scores"]["loose|0.50"]["notes"] == {
        "single": [], "best_of_3": [],
        "manager": ["organisation and model choice together", "unfinished: 3 of 5 runs done"]}
    assert index["scores"]["loose|0.50"]["setups"]["manager"]["half"] is None
    assert index["scores"]["loose|0.50"]["setups"]["single"]["wins"] == [1, 2]


@pytest.mark.parametrize("lo, hi, middle", [(7.5, 10.8, True), (10.0, 25.5, False), (0.0, 8.3, False),
                                            (0.0, 0.0, False), (50.0, 60.0, False)])
def test_a_middle_is_marked_only_where_the_report_gives_one(lo, hi, middle):
    levels = [3, 4, 6, 9, 13, 19, 28, 40]
    half = {"q": 0.5, "steps": (lo + hi) / 2, "lo": lo, "hi": hi, "state": "on"}
    cell = {"steps": levels, "verdicts": {},
            "setups": {"single": {"wins": [5] * 8, "runs": [10] * 8, "fit": {"half": half}, "notes": []}}}
    got = viewer.scores_of(cell, levels)["setups"]["single"]["half"]
    assert got["middle"] is middle and ("middle" in report._steps(half, levels)) is middle


def test_the_page_is_copied_beside_the_data_when_there_is_one(folder, tmp_path):
    page, out = tmp_path / "page", tmp_path / "out"
    for name in ("index.html", "style.css", "js/core.js", "test/core.test.js"):
        (page / name).parent.mkdir(parents=True, exist_ok=True)
        (page / name).write_text(name)
    wrote = viewer.export(folder, out, page=page)
    assert [(out / n).read_text() for n in ("index.html", "style.css", "js/core.js")] == \
        ["index.html", "style.css", "js/core.js"]
    assert not (out / "test").exists() and wrote["files"] == 8


def test_a_new_export_leaves_no_old_race_files(folder, tmp_path):
    out = tmp_path / "out"
    viewer.export(folder, out, page=tmp_path / "no-page")
    fresh = sorted(p.name for p in (out / "data").iterdir())
    for name in ("race-loose-9.99-99.js", "race-tight-0.50-3.js", "notes.txt"):
        (out / "data" / name).write_text("old")
    viewer.export(folder, out, page=tmp_path / "no-page")
    assert sorted(p.name for p in (out / "data").iterdir()) == sorted([*fresh, "notes.txt"])
    assert read_data(out / "data" / "race-tight-0.50-3.js")[0] == "tight|0.50|3"


def test_scores_left_out_for_their_reveal_are_named(folder, tmp_path, capsys):
    viewer.export(folder, tmp_path / "out", page=tmp_path / "no-page")
    assert capsys.readouterr().out == ""
    edit_scores(folder, lambda scores: scores["cells"].append({**scores["cells"][1], "reveal": "given"}))
    index, _ = exported(folder, tmp_path / "out")
    assert capsys.readouterr().out == ("scores left out of the page: toy tight, $0.50, steps given "
                                       "(the runs have their steps hidden)\n")
    assert list(index["scores"]) == ["loose|0.50", "tight|0.50"]


def test_the_command_prints_what_it_wrote(folder, tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["viewer", str(folder), "--out", str(out)]) == 0
    files = [p for p in out.rglob("*") if p.is_file()]
    assert capsys.readouterr().out == (f"{len(lines(folder))} runs, {len(files)} files, "
                                       f"{sum(p.stat().st_size for p in files)} bytes in {out}\n")
