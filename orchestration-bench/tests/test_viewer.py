"""The export for the race page: one run's timeline, on toy runs, and the data files of a whole experiment."""
import hashlib
import json
import re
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


def exported(folder, out, name="practice"):
    """-> (index, shards by key) of one set, its keys without the set's id"""
    viewer.export(folder, out, page=out / "no-page")
    return read_set(out, name)


def read_set(out, name):
    data = dict(read_data(p) for p in (out / "data" / name).iterdir())
    assert all(key.startswith(f"{name}|") for key in data)
    data = {key.split("|", 1)[1]: x for key, x in data.items()}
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
    cells = [(k, n) for k in ("loose", "tight") for n in (3, 6)]
    assert files == ["data/practice/index.js", *(f"data/practice/race-{k}-0.50-{n}.js" for k, n in cells),
                     "data/sets.js"]
    size = {f: (out / f).stat().st_size for f in files}
    of_set = {"runs": len(lines(folder)), "files": 5, "bytes": sum(size.values()) - size["data/sets.js"]}
    assert wrote == {"runs": len(lines(folder)), "files": 6, "bytes": sum(size.values()), "sets": {"practice": of_set},
                     "large": {}}
    assert [read_data(out / f)[0] for f in files] == [
        "practice|index", *(f"practice|{k}|0.50|{n}" for k, n in cells), "sets"]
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
            own = {k: x for k, x in got["setups"][s].items() if k != "ceiling"}
            assert own == {"wins": scored["wins"], "runs": scored["runs"], "half": half}
        assert got["verdicts"] == {s: v["text"] for s, v in cell["verdicts"].items()} and got["verdicts"]
        assert got["tasks"] == {**cell["tasks"], "warn": cell["tasks"]["state"] == "does not fall"} and list(got["tasks"]) == ["state", "why", "warn"]
        assert got["tasks"]["state"] and got["tasks"]["why"]
        assert got["notes"] == {s: x["notes"] for s, x in cell["setups"].items()}
    assert index["scores"]["loose|0.50"]["notes"] == {
        "single": [], "best_of_3": [],
        "manager": ["organisation and model choice together", "unfinished: 3 of 5 runs done"]}
    assert index["scores"]["loose|0.50"]["setups"]["manager"]["half"] is None
    assert index["scores"]["loose|0.50"]["setups"]["single"]["wins"] == [1, 2]


@pytest.mark.parametrize("state,warn", [("falls", False), ("cannot tell", False), ("does not fall", True)])
def test_a_cell_is_warned_of_where_the_scoring_says_that_its_tasks_do_not_fall(folder, tmp_path, state, warn):
    """By the state alone, whatever the reason says, as the report decides which cells it opens with; and of that cell
    alone."""
    def change(scores):
        scores["cells"][0]["tasks"] = {"state": state, "why": "do not trust"}

    edit_scores(folder, change)
    index, _ = exported(folder, tmp_path / "out")
    assert [cell["tasks"]["warn"] for cell in index["scores"].values()] == [warn, False]


def test_the_checkers_pick_is_copied_for_a_best_of_setup_alone(folder, tmp_path):
    def change(scores):
        scores["cells"][0]["setups"]["best_of_3"]["ceiling"]["wins"] = [2, 1]                # not what the runs say
        scores["cells"][1]["setups"]["best_of_3"]["ceiling"]["fit"] = None

    edit_scores(folder, change)
    index, _ = exported(folder, tmp_path / "out")
    loose, tight = json.loads((folder / "scores.json").read_text())["cells"]
    for cell, got in ((loose, index["scores"]["loose|0.50"]), (tight, index["scores"]["tight|0.50"])):
        assert [s for s, x in got["setups"].items() if "ceiling" in x] == ["best_of_3"]
        scored, pick = cell["setups"]["best_of_3"], got["setups"]["best_of_3"]["ceiling"]
        assert (pick["wins"], pick["runs"]) == (scored["ceiling"]["wins"], scored["runs"])   # of the same runs
        if cell is tight:
            assert pick["half"] is None
        else:
            fit = scored["ceiling"]["fit"]["half"]
            assert pick["wins"] == [2, 1] and pick["half"] == {
                **{k: fit[k] for k in ("steps", "lo", "hi", "state")}, "middle": report.has_middle(fit, cell["steps"])}


@pytest.mark.parametrize("lo, hi, middle", [(7.5, 10.8, True), (10.0, 25.5, False), (0.0, 8.3, False),
                                            (0.0, 0.0, False), (50.0, 60.0, False)])
def test_a_middle_is_marked_only_where_the_report_gives_one(lo, hi, middle):
    levels = [3, 4, 6, 9, 13, 19, 28, 40]
    half = {"q": 0.5, "steps": (lo + hi) / 2, "lo": lo, "hi": hi, "state": "on"}
    cell = {"steps": levels, "verdicts": {}, "tasks": {"state": "falls", "why": "as stored"},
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
    assert not (out / "test").exists() and wrote["files"] == 9


def test_a_new_export_leaves_no_old_race_files(folder, tmp_path):
    out = tmp_path / "out"
    viewer.export(folder, out, page=tmp_path / "no-page")
    data = out / "data" / "practice"
    fresh = sorted(p.name for p in data.iterdir())
    for name in ("race-loose-9.99-99.js", "race-tight-0.50-3.js", "notes.txt"):
        (data / name).write_text("old")
    viewer.export(folder, out, page=tmp_path / "no-page")
    assert sorted(p.name for p in data.iterdir()) == sorted([*fresh, "notes.txt"])
    assert read_data(data / "race-tight-0.50-3.js")[0] == "practice|tight|0.50|3"


def test_scores_left_out_for_their_reveal_are_named(folder, tmp_path, capsys):
    viewer.export(folder, tmp_path / "out", page=tmp_path / "no-page")
    assert capsys.readouterr().out == ""
    edit_scores(folder, lambda scores: scores["cells"].append({**scores["cells"][1], "reveal": "given"}))
    index, _ = exported(folder, tmp_path / "out")
    assert capsys.readouterr().out == ("scores left out of the page: small, toy tight, $0.50, steps given "
                                       "(the runs have their steps hidden)\n")
    assert list(index["scores"]) == ["loose|0.50", "tight|0.50"]


def test_the_command_prints_what_it_wrote(folder, tmp_path, capsys, monkeypatch):
    out = tmp_path / "out"
    monkeypatch.setattr(viewer, "LARGE", (biggest := 20_000))
    assert main(["viewer", str(folder), "--out", str(out)]) == 0
    size = {p.relative_to(out).as_posix(): p.stat().st_size for p in out.rglob("*") if p.is_file()}
    of_set = [n for f, n in size.items() if f.startswith("data/practice/")]
    large = {f: n for f, n in size.items() if f.startswith("data/") and n > biggest}
    runs = len(lines(folder))
    assert large and sorted(capsys.readouterr().out.splitlines()) == sorted([
        f"practice: {runs} runs, {len(of_set)} files, {sum(of_set)} bytes",
        *(f"large: {f}, {n} bytes" for f, n in large.items()),
        f"{runs} runs, {len(size)} files, {sum(size.values())} bytes in {out}"])


# ---- several sets ----------------------------------------------------------------------------

CARDS = {"plain": {"about": ["Nothing.", "At all."], "changed": ["Skill."], "beside": ["So.", "And so."]},
         "hard to choose": {"about": ["Choosing."]}}


@pytest.fixture
def notes(tmp_path):
    path = tmp_path / "notes.json"
    path.write_text(json.dumps(CARDS))
    return path


def world(folder, name="Plain", expect=(("single", ">", "best_of_3"),), note=None):
    """A copy of a run folder, as a world's."""
    slug = "world-" + name.lower().replace(" ", "-")
    made = Path(shutil.copytree(folder, folder.parent / slug))
    (made / "world.json").write_text(json.dumps({"id": slug, "name": name, "note": note, "expect": expect}))
    return made


def edit_setups(folder, change):
    exp = json.loads((folder / "experiment.json").read_text())
    exp["setups"] = change(exp["setups"])
    (folder / "experiment.json").write_text(json.dumps(exp))


def one_kind(folder):
    """Leaves the loose tasks alone in a run folder."""
    exp = json.loads((folder / "experiment.json").read_text())
    exp["ladders"] = [p for p in exp["ladders"] if "loose" in p]
    (folder / "experiment.json").write_text(json.dumps(exp))
    kept = [r for r in lines(folder) if r["kind"] == "loose"]
    (folder / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in kept))


def test_two_folders_become_two_sets(folder, notes, tmp_path):
    exported(folder, tmp_path / "alone")
    hard, plain, out = world(folder, "Hard to choose"), world(folder), tmp_path / "out"
    wrote = viewer.export([hard, folder, plain], out, tmp_path / "no-page", notes)
    key, sets = read_data(out / "data" / "sets.js")
    assert key == "sets"                                        # the practice run first, then as in the notes file
    assert [(s["id"], s["name"]) for s in sets] == [
        ("practice", "Practice run"), ("world-plain", "Plain"), ("world-hard-to-choose", "Hard to choose")]
    assert sets[0]["world"] is None
    paths = [p for s in sets for p in (out / "data" / s["id"]).iterdir()]
    assert len({read_data(p)[0] for p in paths}) == len(paths) == 15
    alone = read_set(tmp_path / "alone", "practice")
    assert all(read_set(out, s["id"]) == alone for s in sets)
    assert list(wrote["sets"]) == [s["id"] for s in sets]
    assert wrote["runs"] == 3 * len(lines(folder)) == sum(x["runs"] for x in wrote["sets"].values())
    assert wrote["files"] == 16 and wrote["bytes"] == sum(p.stat().st_size for p in out.rglob("*") if p.is_file())


def test_no_folders_fail_and_clear_nothing(folder, tmp_path):
    out = tmp_path / "out"
    viewer.export(folder, out, tmp_path / "no-page")
    before = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    with pytest.raises(ValueError, match="no run folder"):
        viewer.export([], out, tmp_path / "no-page")
    assert {p: p.read_bytes() for p in out.rglob("*") if p.is_file()} == before


def test_two_folders_of_one_set_fail(folder, tmp_path):
    with pytest.raises(ValueError, match="practice"):
        viewer.export([folder, folder], tmp_path / "out", tmp_path / "no-page")


def test_a_world_carries_its_card(folder, notes, tmp_path):
    expect = [["single", ">", "best_of_3"], ["manager", "not above", "single"], ["manager", "close to", "single"],
              ["best_of_3", "> on short tasks", "single"], ["best_of_3 (checker's pick)", ">", "single_clears_memory"]]
    folders = [world(folder, expect=expect, note="skill, from `2.4` to 3.4."), world(folder, "Hard to choose")]
    edit_setups(folders[0], lambda setups: setups | {"single_clears_memory": setups["single"]})
    one_kind(folders[0])                                        # as the counts on short tasks need
    out = tmp_path / "out"
    viewer.export(folders, out, tmp_path / "no-page", notes)
    plain, hard = (s["world"] for s in read_data(out / "data" / "sets.js")[1])
    assert (plain["about"], plain["changed"]) == (["Nothing.", "At all."], ["Skill."])
    assert plain["note"] == "skill, from `2.4` to 3.4."
    assert plain["planted"] == [
        "We set this up so that the single agent should finish longer tasks than the three separate tries.",
        "We set this up so that the manager with workers should not finish longer tasks than the single agent.",
        "We set this up so that the manager with workers and the single agent should finish tasks of about the same "
        "length.",
        "We set this up so that the three separate tries should finish more of the short tasks than the single agent.",
        "We set this up so that the checker's pick among the three tries should finish longer tasks than the single "
        "agent that clears its memory."]
    assert [(p["a"]["setup"], p["a"]["ceiling"], p["relation"], p["b"]["setup"], p["b"]["ceiling"])
            for p in plain["pairs"]] == [
        ("single", False, ">", "best_of_3", False), ("manager", False, "not above", "single", False),
        ("manager", False, "close to", "single", False), ("best_of_3", False, "> on short tasks", "single", False),
        ("best_of_3", True, ">", "single_clears_memory", False)]
    assert plain["pairs"][0] == {"a": {"setup": "single", "ceiling": False},
                                 "b": {"setup": "best_of_3", "ceiling": False}, "relation": ">", "compared": False}
    assert len(plain["pairs"]) == len(plain["planted"])
    assert plain["beside"] == ["So.", "And so."]
    assert (hard["note"], hard["changed"], hard["beside"]) == (None, None, None)


def test_a_pair_says_whether_the_scoring_compared_the_two(folder, notes, tmp_path):
    expect = [["manager", ">", "single"], ["single", "not above", "manager"], ["single", ">", "best_of_3"],
              ["best_of_3 (checker's pick)", ">", "manager"], ["manager", "close to", "best_of_3"]]
    of = world(folder, expect=expect)

    def told(contrasts):                                        # of each cell, the baselines `manager` was held against
        def change(scores):
            assert len(scores["cells"]) == 2 and all(c["contrasts"] for c in scores["cells"])
            for cell, baselines in zip(scores["cells"], contrasts):
                cell["contrasts"] = [{"team": "manager", "baseline": b} for b in baselines]
        edit_scores(of, change)
        viewer.export(of, tmp_path / "out", tmp_path / "no-page", notes)
        return [p["compared"] for p in read_data(tmp_path / "out" / "data" / "sets.js")[1][0]["world"]["pairs"]]

    viewer.export(of, tmp_path / "out", tmp_path / "no-page", notes)            # as the scoring wrote them
    assert [p["compared"] for p in read_data(tmp_path / "out" / "data" / "sets.js")[1][0]["world"]["pairs"]] == [
        True, True, False, False, True]
    assert told([["single"], ["single"]]) == [True, True, False, False, False]  # from the contrasts, not the verdicts
    with pytest.raises(ValueError, match="one kind of task or budget and not in another"):
        told([["single"], []])


@pytest.mark.parametrize("quiet", [False, True])
def test_the_index_says_whether_the_checks_mark_single_steps(folder, tmp_path, quiet):
    """`toy-quiet` calls every piece `ok` and tells only whether the whole passes."""
    seen = 0
    for path in (folder / "logs").glob("*.jsonl"):
        log = [json.loads(line) for line in path.read_text().splitlines()]
        for e in log:
            if e["e"] == "check" and e["level"] == "visible":
                seen += any(status != "ok" for _, status in e["pieces"].values())
                if quiet:
                    e["pieces"] = {n: [sha, "ok"] for n, (sha, _) in e["pieces"].items()}
        path.write_text("".join(json.dumps(e) + "\n" for e in log))
    assert seen                                                 # the runs have wrong steps for the checks to mark
    assert exported(folder, tmp_path / "out")[0]["marks"] is not quiet


def short_world(work, expect):
    """A world's run folder written by hand, one kind and budget: of each (setup, steps), which tasks finished."""
    for name in ("configs", "ladders", "prices"):
        (work / name).symlink_to(HERE / name)
    finished = {("single", 3): (True, False), ("single", 4): (False, False), ("single", 6): (True, False),
                ("single", 9): (True, True), ("best_of_3", 3): (True, True), ("best_of_3", 4): (True, False),
                ("best_of_3", 6): (True, True), ("best_of_3", 9): (False, True)}
    folder, rows = work / "runs" / "short", []
    for where in (folder / "logs", work / "tasks" / "toy-loose"):
        where.mkdir(parents=True)
    for (setup, steps), ends in finished.items():
        for number, done in enumerate(ends):
            task_id = f"toy-loose-{steps:03}-{number:04}"
            run_id, status = f"{setup}__0.50__{task_id}", "finished" if done else "failed"
            (work / "tasks" / "toy-loose" / f"{task_id}.json").write_text(json.dumps({"nodes": []}))
            events = [{"e": "start", "spec": {"run_id": run_id, "budget_usd": "0.50"}},
                      {"e": "end", "spent": 0, "wall_s": 1.0, "status": status, "stop": "done", "steps_standing": 0}]
            (folder / "logs" / f"{run_id}.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
            rows.append({"run_id": run_id, "setup": setup, "budget_usd": "0.50", "task_id": task_id, "kind": "loose",
                         "steps": steps})
    (folder / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (folder / "experiment.json").write_text(json.dumps({
        "name": "short", "client": {"kind": "sim"}, "settings": {"reveal": "hidden"}, "budgets_usd": ["0.50"],
        "ladders": ["ladders/toy-loose.json"], "setups": {"single": SINGLE, "best_of_3": BEST}}))
    (folder / "scores.json").write_text(json.dumps({"cells": []}))
    (folder / "world.json").write_text(json.dumps({"id": "world-plain", "name": "Plain", "note": None,
                                                   "expect": expect}))
    return folder


def test_a_pattern_about_short_tasks_carries_the_counts_on_the_first_three_lengths(notes, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder = short_world(tmp_path, [["best_of_3", "> on short tasks", "single"], ["best_of_3", ">", "single"]])
    viewer.export(folder, tmp_path / "out", tmp_path / "no-page", notes)
    short, longer = read_data(tmp_path / "out" / "data" / "sets.js")[1][0]["world"]["pairs"]
    assert short["short"] == {"steps": [3, 4, 6], "a": {"wins": 5, "runs": 6}, "b": {"wins": 2, "runs": 6}}
    assert "short" not in longer


@pytest.mark.parametrize("key, more", [("budgets_usd", "1.00"), ("ladders", "ladders/toy-tight.json")])
def test_counts_on_short_tasks_are_not_pooled_over_kinds_or_budgets(notes, tmp_path, monkeypatch, key, more):
    monkeypatch.chdir(tmp_path)
    folder = short_world(tmp_path, [["best_of_3", "> on short tasks", "single"]])
    exp = json.loads((folder / "experiment.json").read_text())
    exp[key].append(more)
    (folder / "experiment.json").write_text(json.dumps(exp))
    with pytest.raises(ValueError, match="one kind of task and one budget"):
        viewer.export(folder, tmp_path / "out", tmp_path / "no-page", notes)


def test_the_checkers_pick_on_short_tasks_cannot_be_counted(notes, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder = short_world(tmp_path, [["best_of_3 (checker's pick)", "> on short tasks", "single"]])
    with pytest.raises(ValueError, match="checker's pick"):
        viewer.export(folder, tmp_path / "out", tmp_path / "no-page", notes)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("change, named", [
    ({"name": "Slips add up"}, "Slips add up"),
    ({"name": "Hard to choose", "note": "Changed."}, "Hard to choose"),             # and the notes do not say so
    ({"expect": [["single", "far above", "manager"]]}, "far above"),
    ({"expect": [["single", ">", "committee"]]}, "committee"),
    ({"expect": [["single", ">", "single_clears_memory"]]}, "single_clears_memory")])     # not one of this set's
def test_a_world_that_cannot_be_told_fails_and_writes_nothing(folder, notes, tmp_path, change, named):
    out = tmp_path / "out"
    with pytest.raises(ValueError, match=named):
        viewer.export([folder, world(folder, **change)], out, tmp_path / "no-page", notes)
    assert not out.exists()


def test_the_real_notes_cover_the_real_worlds():
    file = json.loads((HERE / "configs" / "practice-worlds.json").read_text())
    worlds = file["worlds"]
    told = json.loads(viewer.NOTES.read_text())
    assert list(told) == list(worlds)                           # the page shows them in this order
    assert all(x["about"] and x["changed"] for x in told.values())
    for name, x in worlds.items():
        card = viewer.card_of({"name": name.capitalize(), "note": None, **x}, told)
        assert card["planted"] and len(card["pairs"]) == len(card["planted"])
        setups = file["base"]["setups"] | x.get("setups", {})
        assert {p[side]["setup"] for p in card["pairs"] for side in "ab"} <= setups.keys()


def test_every_world_the_plain_worlds_note_names_says_what_was_changed():
    """The note covers them all but the one it leaves out; a world with no note of its own would else export none."""
    worlds = json.loads((HERE / "configs" / "practice-worlds.json").read_text())["worlds"]
    told = json.loads(viewer.NOTES.read_text())
    said = re.search(r"here and in all worlds but `([^`]+)`", worlds["plain"]["note"])
    assert said and said[1] in worlds
    for name in worlds.keys() - {said[1]}:
        card = viewer.card_of({"name": name.capitalize(), "note": None, **worlds[name]}, told)
        assert card["changed"] and "more likely to get a step right than they were at first" in card["changed"][0], name


def test_setups_come_in_showing_order(folder, tmp_path):
    before, _ = exported(folder, tmp_path / "before")
    rows = [[before["setups"][r[0]]["id"], *r[1:]] for r in before["runs"]]
    edit_setups(folder, lambda s: {"zz": s["single"], "best_of_3": s["best_of_3"], "aa": s["manager"],
                                   "manager": s["manager"], "single": s["single"]})
    index, _ = exported(folder, tmp_path / "after")
    ids = [s["id"] for s in index["setups"]]
    assert ids == ["single", "manager", "best_of_3", "zz", "aa"]
    assert [[ids[r[0]], *r[1:]] for r in index["runs"]] == rows and index["races"] == before["races"]


def test_a_redone_run_has_one_row_for_its_last_attempt(folder, tmp_path):
    """Its first attempt broke: void, with other money and another end than the second."""
    results = lines(folder)
    i, good = next((i, r) for i, r in enumerate(results) if r["setup"] == "manager" and r["status"] == "finished")
    log = folder / "logs" / f"{good['run_id']}.jsonl"
    events = [json.loads(line) for line in log.read_text().splitlines()]

    def write(run_id, **end):
        events[0]["spec"]["run_id"] = run_id
        (folder / "logs" / f"{run_id}.jsonl").write_text(
            "".join(json.dumps(e) + "\n" for e in [*events[:-1], {**events[-1], **end, "run_id": run_id}]))
        return {**good, **end, "run_id": run_id}

    void = write(good["run_id"], status="void", stop="check broke", spent=1, steps_standing=0)
    again = write(f"{good['run_id']}.r2")
    (folder / "results.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in [*results[:i], void, again, *results[i + 1:]]))
    index, shards = exported(folder, tmp_path / "out")
    assert len(index["runs"]) == len(results)
    number = int(good["task_id"][-4:])
    row, = [r for r in index["runs"] if (index["setups"][r[0]]["id"], index["kinds"][r[1]], index["levels"][r[3]], r[4])
            == ("manager", good["kind"], good["steps"], number)]
    kept = shards[f"{good['kind']}|0.50|{good['steps']}"]["tasks"][str(number)]["runs"]["manager"]
    assert kept["run"] == again["run_id"] and kept["outcome"] == 0
    assert row[5:] == [kept["outcome"], kept["standing"], kept["spent"], kept["wall"]]
    assert viewer.export(folder, tmp_path / "out", tmp_path / "no-page")["runs"] == len(results)


def test_one_folder_still_exports(folder, tmp_path):
    for given in (folder, str(folder), [folder]):
        viewer.export(given, tmp_path / "out", tmp_path / "no-page")
        assert [s["id"] for s in read_data(tmp_path / "out" / "data" / "sets.js")[1]] == ["practice"]


def test_old_set_folders_are_cleared(folder, notes, tmp_path):
    """Also the files of the page's first layout, one set directly in `data`. What is not ours stays."""
    out = tmp_path / "out"
    data = out / "data"
    viewer.export([folder, world(folder), world(folder, "Hard to choose")], out, tmp_path / "no-page", notes)
    kept = [out / "other.txt", data / "world-map" / "map.js", data / "world-plain" / "notes.txt", data / "race.txt"]
    for path in (*kept, data / "index.js", data / "race-loose-0.50-3.js"):
        path.parent.mkdir(exist_ok=True)
        path.write_text("old")
    viewer.export(folder, out, tmp_path / "no-page", notes)
    left = {p for p in out.rglob("*") if p.is_file()}
    assert left == {*kept, data / "sets.js", *(data / "practice").iterdir()}
    assert not (data / "world-hard-to-choose").exists()


# ---- sets with texts: real tasks and checkers -------------------------------------------------

MADE = ("No model wrote this. A simulated agent hands in the task's own answer for a step, or one of the wrong "
        "versions made with the task.")
STEPS = ("n01", "n02", "target")
RIGHT = {n: f"the answer to {n}: é ∀ </script>\r\n\tlast line\n" for n in STEPS}
BAD, SLIP = "a wrong n01", "a wrong n02 that passes"


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def key(text):
    return sha(text)[:12]


def called(number, agent, t0, t1, kind="solve", prompt="go on"):
    role = {"boss": "manager", "solver": "solver", "worker": "worker", "picker": "picker"}[agent.split("/")[-1]]
    return {"e": "call", "t": t1, "call": number, "agent": agent, "role": role, "kind": kind, "t0": t0, "t1": t1,
            "cost": 10**10, "prompt_sha": prompt, "reply_sha": "said"}


def checked(by, t, pieces, goal="*", level="visible", ok=False, matched=()):
    """`pieces`: step -> its text, or (text, status) where the status is not `ok`"""
    pieces = {n: [x, "ok"] if isinstance(x, str) else list(x) for n, x in pieces.items()}
    return {"e": "check", "t": t, "by": by, "goal": goal, "level": level, "ok": ok, "pieces": pieces,
            "matched": {n: n for n in matched}}


def proposed(ctx, t, pieces):
    return {"e": "propose", "t": t, "ctx": ctx, "pieces": pieces}


def ended(t, status="failed", stop="money", standing=0):
    return {"e": "end", "t": t, "status": status, "stop": stop, "spent": 10**10, "wall_s": t,
            "steps_standing": standing}


R1, R2, R3 = (RIGHT[n] for n in STEPS)
HIDDEN = {                               # the steps hidden: every check is of the whole answer
    "single": [
        called(1, "root/solver", 0, 5, prompt="ask single"),
        checked("root/solver", 6.004, {"n01": BAD}), proposed("root", 6.004, {"n01": BAD}),
        called(2, "root/solver", 6.004, 9), checked("root/solver", 10, {"n01": BAD, "n02": SLIP}),
        proposed("root", 10, {"n01": BAD, "n02": SLIP}),
        called(3, "root/solver", 10, 12), checked("root/solver", 13, {"n01": R1, "n02": SLIP}),
        proposed("root", 13, {"n01": R1, "n02": SLIP}),
        called(4, "root/solver", 13, 15), checked("root/solver", 16, {"n01": (BAD, "error: line 1"), "n02": SLIP}),
        checked("root", 16, {"n01": R1, "n02": SLIP}, level="final", matched=["n01"]), ended(16, standing=1)],
    "manager": [
        called(1, "root/boss", 0, 4, "plan", "ask boss"),
        called(3, "root/r1-n02/worker", 4, 6, prompt="ask worker"), checked("root/r1-n02/worker", 7, {"n02": R2}),
        called(2, "root/r1-n01/worker", 4, 8, prompt="ask worker"), checked("root/r1-n01/worker", 9, {"n01": R1}),
        proposed("root/r1-target", 10, {"n01": R1, "n02": R2, "target": SLIP}),
        proposed("root", 11, {"n01": R1, "n02": R2, "target": R3}),
        checked("root/boss", 12, {"n01": R1, "n02": R2, "target": R3}, ok=True),
        checked("root", 12, {"n01": R1, "n02": R2, "target": R3}, level="final", ok=True, matched=STEPS),
        checked("root/r1-target", 12, {"n01": R1, "n02": R2, "target": SLIP}, level="final"),
        ended(12, "finished", "done", 3)],
    "best_of_3": [
        called(2, "root/try2/solver", 0, 2, prompt="ask try"), checked("root/try2/solver", 3, {"n01": R1}),
        proposed("root/try2", 3, {"n01": R1}),
        called(1, "root/try1/solver", 0, 3, prompt="ask try"), checked("root/try1/solver", 4, {"n01": BAD}),
        proposed("root/try1", 4, {"n01": BAD}),
        proposed("root", 5, {"n01": BAD}), called(4, "root/picker", 5, 6, "pick", "choose"),
        proposed("root", 6, {"n01": R1}),
        checked("root", 6, {"n01": R1}, level="final", matched=["n01"]), ended(6, standing=1)]}
GIVEN = {                                # the steps given: a check of a step names it
    "single": [
        called(1, "root/solver", 0, 5, prompt="ask single"),            # one reply with two pieces, checked one by one
        checked("root/solver", 6, {"n01": (BAD, "wrong")}, "n01"),
        checked("root/solver", 7, {"n02": SLIP}, "n02", ok=True),
        proposed("root", 7, {"n01": BAD, "n02": SLIP}),
        called(2, "root/solver", 7, 9), checked("root/solver", 10, {"n01": R1}, "n01", ok=True),
        proposed("root", 10, {"n01": R1, "n02": SLIP}),
        called(3, "root/solver", 10, 12), checked("root/solver", 13, {"target": R3}, "target", ok=True),
        checked("root/solver", 14, {"n01": R1, "n02": SLIP, "target": R3}),
        proposed("root", 14, {"n01": R1, "n02": SLIP, "target": R3}),
        called(4, "root/solver", 14, 16), checked("root/solver", 17, {"n02": SLIP}, "n02", ok=True),       # as before
        checked("root/solver", 18, {"n01": R1, "n02": SLIP, "target": R3}),
        called(5, "root/solver", 18, 20),                               # cut: no piece, so nothing is checked
        called(6, "root/solver", 20, 22), checked("root/solver", 23, {"n01": R1}, "n01", ok=True),
        checked("root", 23, {"n01": R1, "n02": SLIP, "target": R3}, level="final", matched=["n01"]),
        ended(23, standing=1)],
    "manager": [
        called(1, "root/boss", 0, 4, "plan", "ask boss"),
        called(3, "root/r1-n02/worker", 4, 6), checked("root/r1-n02/worker", 7, {"n02": R2}, "n02", ok=True),
        called(2, "root/r1-n01/worker", 4, 8), checked("root/r1-n01/worker", 9, {"n01": (BAD, "wrong")}, "n01"),
        proposed("root", 9, {"n02": R2}), checked("root", 9, {"n02": R2}, level="final", matched=["n02"]),
        ended(9, standing=1)],
    "best_of_3": [
        called(1, "root/try1/solver", 0, 3, prompt="ask try"),
        checked("root/try1/solver", 4, {"n01": R1}, "n01", ok=True), proposed("root/try1", 4, {"n01": R1}),
        proposed("root", 4, {"n01": R1}), checked("root", 4, {"n01": R1}, level="final", matched=["n01"]),
        ended(4, standing=1)]}


def recorded(work, domain="code", reveal="hidden", logs=None, name=None):
    """A run folder written by hand, of one task of 3 steps, whose logs name their texts by hash as real ones do."""
    logs = logs or (GIVEN if reveal == "given" else HIDDEN)
    for link in ("configs", "ladders", "prices"):
        if not (work / link).exists():
            (work / link).symlink_to(HERE / link)
    folder, task_id = work / "runs" / (name or f"{domain}-{reveal}"), f"{domain}-loose-003-0000"
    tasks = work / "tasks" / f"{domain}-loose"
    for where in (folder / "logs", folder / "texts", tasks):
        where.mkdir(parents=True, exist_ok=True)
    (tasks / f"{task_id}.json").write_text(json.dumps({"reference": RIGHT, "nodes": [
        {"name": n, "deps": list(STEPS[:i])} for i, n in enumerate(STEPS)]}))

    def kept(text):
        (folder / "texts" / sha(text)).write_bytes(text.encode())
        return sha(text)

    rows = []
    for setup, events in logs.items():
        run_id, events = f"{setup}__0.50__{task_id}", json.loads(json.dumps(events))
        for e in events:
            if e["e"] == "call":
                e |= {k: kept(e[k]) for k in ("prompt_sha", "reply_sha")}
            elif e["e"] == "propose":
                e["pieces"] = {n: kept(x) for n, x in e["pieces"].items()}
            elif e["e"] == "check":
                e["pieces"] = {n: [kept(x), said] for n, (x, said) in e["pieces"].items()}
        start = {"e": "start", "t": 0, "spec": {"run_id": run_id, "budget_usd": "0.50"}}
        (folder / "logs" / f"{run_id}.jsonl").write_text("".join(json.dumps(e) + "\n" for e in [start, *events]))
        rows.append({"run_id": run_id, "setup": setup, "budget_usd": "0.50", "task_id": task_id, "kind": "loose",
                     "steps": 3})
    (folder / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (folder / "experiment.json").write_text(json.dumps({
        "name": folder.name, "client": {"kind": "sim"}, "settings": {"reveal": reveal}, "budgets_usd": ["0.50"],
        "ladders": [f"ladders/{domain}-loose.json"],
        "setups": {"single": SINGLE, "manager": MANAGER, "best_of_3": BEST}}))
    (folder / "scores.json").write_text(json.dumps({"cells": []}))
    return folder


@pytest.fixture
def work(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def shown(work, folder):
    """Exports one hand-made folder -> its entry in sets.js, its timelines by setup, and its texts by key"""
    viewer.export(folder, work / "out", work / "no-page")
    (one,), files = read_data(work / "out" / "data" / "sets.js")[1], work / "out" / "data"
    name, texts = read_data(files / one["id"] / "texts-loose-0.50-3.js")
    assert name == f"{one['id']}|texts|loose|0.50|3"
    name, shard = read_data(files / one["id"] / "race-loose-0.50-3.js")
    assert name == f"{one['id']}|loose|0.50|3"
    return one, shard["tasks"]["0"]["runs"], texts


def keyed(*steps):
    """[(t, text), ...] of each step -> as the page gets them"""
    return [[[t, key(text)] for t, text in step] for step in steps]


def test_each_kind_of_folder_is_a_set_with_its_name_and_group(folder, experiment, work):
    folders = [recorded(work, d, r) for d in ("lean", "code") for r in ("given", "hidden")]
    for ladder in ("smoke-toy-loose", "smoke-toy-tight"):
        shutil.copytree(experiment / "tasks" / ladder, work / "tasks" / ladder)
    viewer.export([world(folder), *folders, folder], work / "out", work / "no-page")
    sets = read_data(work / "out" / "data" / "sets.js")[1]
    assert [(s["id"], s["name"], s["group"], s["world"] is None, s["info"] is None) for s in sets] == [
        ("practice", "Practice run", "runs", True, True),
        ("code", "Coding tasks", "runs", True, False),
        ("code-given", "Coding tasks, steps given", "runs", True, False),
        ("lean", "Lean proofs", "runs", True, False),
        ("lean-given", "Lean proofs, steps given", "runs", True, False),
        ("world-plain", "Plain", "worlds", False, True)]
    for s in sets[1:5]:
        assert set(s["info"]) == {"about", "more", "made", "over_scores"} and s["info"]["made"] == MADE


EXPECTED = {                             # by hand from the logs above: of each try, of each step, what stood from when
    "hidden": {"single": [keyed([(6, BAD), (13, R1), (16, BAD), (16, R1)], [(10, SLIP)], [])],
               "manager": [keyed([(9, R1)], [(7, R2)], [(10, SLIP), (11, R3)])],
               "best_of_3": [keyed([(4, BAD)], [], []), keyed([(3, R1)], [], []), keyed([], [], [])]},
    "given": {"single": [keyed([(6, BAD), (10, R1)], [(7, SLIP)], [(13, R3)])],
              "manager": [keyed([(9, BAD)], [(7, R2)], [])],
              "best_of_3": [keyed([(4, R1)], [], []), keyed([], [], []), keyed([], [], [])]}}


@pytest.mark.parametrize("domain", ["code", "lean"])
@pytest.mark.parametrize("reveal", ["hidden", "given"])
def test_the_texts_of_each_step_and_when_they_stood(work, domain, reveal):
    """Of the root of the tries, only its answer counts: what it held before is no try's. A final check of a worker's
    own answer changes nothing."""
    folder = recorded(work, domain, reveal)
    _, runs, texts = shown(work, folder)
    assert {setup: tl["texts"] for setup, tl in runs.items()} == EXPECTED[reveal]
    assert {setup: tl["asked"] for setup, tl in runs.items()} == {
        "single": key("ask single"), "manager": key("ask boss"), "best_of_3": key("ask try")}
    assert {setup: tl["agents"][tl["asker"]]["role"] for setup, tl in runs.items()} == {
        "single": "solver", "manager": "manager", "best_of_3": "solver"}
    assert runs["best_of_3"]["agents"][runs["best_of_3"]["asker"]]["id"] == "root/try1/solver"
    named = {k for tl in runs.values() for scope in tl["texts"] for step in scope for _, k in step}
    assert texts.keys() == named | {tl["asked"] for tl in runs.values()}
    stored = {p.name[:12]: p.read_bytes() for p in (folder / "texts").iterdir()}
    assert {k: x.encode() for k, x in texts.items()} == {k: stored[k] for k in texts}
    assert key("said") in stored and key("said") not in texts          # nothing the page cannot show


def test_two_texts_with_one_key_fail_the_export(work, monkeypatch):
    folder = recorded(work)
    monkeypatch.setattr(viewer, "KEY", 0)
    with pytest.raises(ValueError, match="two different texts .* share the key"):
        viewer.export(folder, work / "out", work / "no-page")
    assert not (work / "out").exists()


def test_with_the_steps_given_calls_and_checks_are_on_the_step_the_log_names(work):
    _, runs, _ = shown(work, recorded(work, reveal="given"))
    # a reply with two pieces, one, the last step, a piece handed in unchanged, a cut reply, which waits for the next
    assert [e[5] for e in calls(runs["single"])] == [[0, 1], [0], [2], [1], [0], [0]]
    assert {runs["manager"]["agents"][e[3]]["id"]: e[5] for e in calls(runs["manager"])} == {
        "root/boss": [], "root/r1-n01/worker": [0], "root/r1-n02/worker": [1]}
    assert [e[6] for e in checks(runs["single"])] == [
        [[0, 3]], [[1, 2]], [[0, 1]], [[2, 1]], [], [], [], [], [[2, 5]]]
    assert [e[6] for e in checks(runs["manager"])] == [[[1, 1]], [[0, 3]], []]


def test_a_right_piece_is_right_though_the_visible_check_does_not_say_so(work):
    """The checkers of code, and of Lean with the steps hidden, leave `matched` empty until the final check. The toy
    checker fills it in every check, with the pieces that are the task's own."""
    _, runs, _ = shown(work, recorded(work))
    assert [e[6] for e in checks(runs["single"])] == [[[0, 2]], [[1, 2]], [[0, 1]], [[0, 3]], [[0, 1]]]
    assert [e[6] for e in checks(runs["manager"])] == [[[1, 1]], [[0, 1]], [[2, 1]], [], []]
    assert [e[3:7] for e in checks(runs["best_of_3"])] == [
        [1, False, False, [[0, 1]]], [0, False, False, [[0, 2]]], [1, True, False, []]]


def test_a_right_piece_that_the_final_check_does_not_match_has_a_state_of_its_own(work):
    """The final check matches a piece only if what it builds on is right too. The task's own answer over a wrong or
    missing step is not wrong itself; a made wrong version is, whether the check calls it `ok` or not."""
    def last(pieces, matched=(), by="root"):
        return checked(by, 9, pieces, level="final", matched=matched)

    seen = {"n01": BAD, "n02": R2, "target": R3}
    logs = {"single": [checked("root/solver", 5, seen), last(seen), ended(9)],
            "manager": [checked("root/boss", 5, {"n01": R1, "n02": SLIP}),                # the last step was never solved
                        last({"n01": (R1, "error: no n02"), "n02": (SLIP, "wrong")}), ended(9)],
            "best_of_3": [checked("root/try1/solver", 5, {"n02": R2}), proposed("root/try1", 5, {"n02": R2}),
                          proposed("root", 6, {"n02": R2}), last({"n02": R2}), last({"n02": R2}, by="root/try1"),
                          ended(9)]}
    for domain in ("code", "lean"):
        _, runs, _ = shown(work, recorded(work, domain, logs=logs))
        assert [e[6] for e in checks(runs["single"])] == [[[0, 2], [1, 1], [2, 1]], [[1, 5], [2, 5]]]
        assert [e[6] for e in checks(runs["manager"])] == [[[0, 1], [1, 2]], [[0, 5], [1, 3]]]
        assert [e[6] for e in checks(runs["best_of_3"])] == [[[1, 1]], [[1, 5]], []]
        assert all(tl["standing"] == 0 for tl in runs.values())
        assert read_data(work / "out" / "data" / domain / "index.js")[1]["rests"] is True


def test_in_a_try_no_final_check_judged_a_right_piece_over_a_wrong_or_missing_step_rests_at_the_end(work):
    """Only the answer handed in gets a final check, and a try that passed one of its own. Of any other try nothing says at
    the end that a step it builds on is wrong, so the tries of one lane would be told differently. The state comes when the
    lane ends, and only over a step that is wrong or was never handed in, directly or further down."""
    chain = [("n01", []), ("n02", ["n01"]), ("n03", ["n02"]), ("target", [])]
    answers = {n: f"own {n}" for n, _ in chain}
    own1, own2, own3, last = answers.values()

    def told(tries, *more, setup=BEST, answers=answers):
        log = [{"e": "start", "t": 0, "spec": {"run_id": "x", "budget_usd": "0.50"}}]
        for by, pieces in tries.items():
            log += [checked(f"{by}/solver", 5, pieces), proposed(by, 5, pieces)]
        tl = viewer.rounded(viewer.timeline([*log, *more, ended(9.004)], chain, setup, answers))
        ids = [a["id"] for a in tl["agents"]]
        assert [e[1] for e in tl["ev"]] == sorted(e[1] for e in tl["ev"])
        return tl, [[ids[e[2]], *e[3:]] for e in checks(tl) if e[1] == tl["wall"]]

    # a wrong step under two others, one directly and one further down; a step never handed in; and nothing amiss
    tl, at_end = told({"root/try1": {"n01": BAD, "n02": own2, "n03": own3, "target": last}, "root/try2": {"n03": own3},
                       "root/try3": {"n01": own1, "n02": own2, "n03": SLIP}})
    assert at_end == [["root/try1", 0, False, False, [[1, 5], [2, 5]]], ["root/try2", 1, False, False, [[2, 5]]]]
    assert [right_at_end(tl, i) for i in range(3)] == [1, 0, 2]
    # the text that counts is the one that stands at the end
    assert told({"root/try1": {"n01": BAD, "n02": own2}}, checked("root/try1/solver", 6, {"n01": own1}))[1] == []

    # a try that a final check judged keeps what that check said: its own, or that of the answer handed in, which is of
    # every try that ended with it. A worker's own answer is no try's.
    over = {"n01": BAD, "n02": own2}
    final = checked("root", 9, over, level="final", matched=["n02"])             # as Lean's may
    _, at_end = told({"root/try1": over, "root/try2": over, "root/try3": {"n02": own2}}, proposed("root", 9, over), final)
    assert [e for e in at_end if e[-1]] == [["root/try3", 2, False, False, [[1, 5]]]]
    assert not any(e[-1] for e in told({"root/try1": over}, {**final, "by": "root/try1"})[1])
    single = {"root": over}
    assert not any(e[-1] for e in told(single, final, setup=SINGLE)[1])
    assert told(single, setup=SINGLE)[1] == [["root", 0, False, False, [[1, 5]]]]
    # a set without texts has no such state
    assert not any(s == 5 for e in checks(told({"root/try1": over}, answers=None)[0]) for _, s in e[6])


def test_the_index_says_whether_that_state_is_in_the_set(work):
    for reveal, name, there in (("hidden", "code", False), ("given", "code-given", True)):
        shown(work, recorded(work, reveal=reveal))
        assert read_data(work / "out" / "data" / name / "index.js")[1]["rests"] is there


def test_the_facts_in_a_sets_sentences_come_from_its_runs(work):
    """How long the tasks are, how many runs there are and the money are filled in from the folder, not written down."""
    notes = json.loads(viewer.SET_NOTES.read_text())
    assert list(notes) == ["code", "code-given", "lean", "lean-given"]
    for domain in ("code", "lean"):
        for reveal in ("hidden", "given"):
            one, _, _ = shown(work, recorded(work, domain, reveal))
            info, own = one["info"], notes[one["id"]]
            assert list(info) == ["about", "more", "made", "over_scores"]
            assert [len(info["about"]), len(info["more"])] == [len(own["about"]), len(own["more"])] and info["more"]
            both = info["about"] + info["more"]
            assert not any(c in x for x in both for c in "{}") and all(x.endswith(".") for x in both)
            assert any("3 steps" in x for x in both)
            assert any("1 run " in x and "$0.50" in x and "3 runs in all, over the three setups" in x for x in both)


def test_a_set_with_its_steps_given_says_so_first_and_over_the_scores(work):
    """That the agents were told the steps, and that such a set is for diagnosis, lead on its card; the second stands
    over its scores too, in the same words. With the steps hidden neither is said."""
    for domain in ("code", "lean"):
        for reveal in ("hidden", "given"):
            info = shown(work, recorded(work, domain, reveal))[0]["info"]
            diagnosis = [x for x in info["about"] if "for diagnosis only" in x]
            told = [x for x in info["about"] if x.startswith("The agents were told the steps: ")]
            assert len(diagnosis) == len(told) == (reveal == "given")
            assert info["over_scores"] == (diagnosis[0] if reveal == "given" else None)
            assert not any("diagnosis" in x or "were told the steps" in x for x in info["more"])
            assert any("are real; the agents are simulated" in x for x in info["about"])


def test_the_real_set_notes_say_what_the_real_folders_hold():
    index = {"levels": [3, 4, 6, 9], "budgets": ["0.15", "0.50"], "kinds": ["loose", "tight"], "setups": [0, 1, 2],
             "runs": [[s, k, b, n, i] for s in range(3) for k in range(2) for b in range(2) for n in range(4)
                      for i in range(5)]}
    for name in ("code", "code-given", "lean", "lean-given"):
        info = viewer.info_of(name, index)
        about = " ".join(info["about"] + info["more"])
        assert "3, 4, 6 or 9 steps" in about and "5 runs" in about and "240 runs in all, over the three setups" in about
        assert "$0.15" in about and "$0.50" in about


def test_a_set_in_which_a_step_can_end_right_by_itself_says_that_the_count_of_right_steps_can_fall():
    """Which sets do is counted from the logs by the page's own checks (`rests` of the index). In Lean's a checker can count
    such a step all the same, in one recorded run, so there the sentence says `usually`."""
    said = {name: [x for x in told["more"] if "the count of right steps can fall" in x]
            for name, told in json.loads(viewer.SET_NOTES.read_text()).items()}
    assert [len(said[x]) for x in ("code", "code-given", "lean", "lean-given")] == [1, 1, 0, 1]
    assert ["usually" in said[x][0] for x in ("code", "code-given", "lean-given")] == [False, False, True]


def test_a_set_without_texts_has_no_trace_of_them(folder, notes, tmp_path):
    out = tmp_path / "out"
    viewer.export([folder, world(folder)], out, tmp_path / "no-page", notes)
    assert not list(out.rglob("texts-*"))
    for s in read_data(out / "data" / "sets.js")[1]:
        assert list(s) == ["id", "name", "world", "group", "info"] and s["info"] is None
        for shard in read_set(out, s["id"])[1].values():
            assert not any({"texts", "asked", "asker"} & tl.keys() for t in shard["tasks"].values() for tl in t["runs"].values())


def test_a_set_without_texts_is_byte_for_byte_what_it_was_before_there_were_texts(work, notes):
    """`tests/frozen` holds what the exporter of stage 2 wrote from this same hand-made folder. Only `sets.js` has more:
    `group` and `info`."""
    made = recorded(work, "toy")
    viewer.export([made, world(made)], work / "out", work / "no-page", notes)
    data = work / "out" / "data"
    for name in ("practice", "world-plain"):
        assert sorted(p.name for p in (data / name).iterdir()) == ["index.js", "race-loose-0.50-3.js"]
        for path in (data / name).iterdir():
            before = (HERE / "tests" / "frozen" / f"viewer-{path.name}").read_bytes()
            after = path.read_bytes()
            if path.name == "index.js":                       # since then it also says of each cell whether to warn of its tasks
                assert after.count(b',"warn":false}') == len(read_data(path)[1]["scores"])
                after = after.replace(b',"warn":false}', b"}")
            assert after == before.replace(b'"practice|', f'"{name}|'.encode(), 1), path
    first = (data / "sets.js").read_text().split("},{")[0]
    assert first == 'Race.put("sets",[{"id":"practice","name":"Practice run","world":null,"group":"runs","info":null'


def test_old_texts_are_cleared(folder, work, experiment, monkeypatch):
    made = recorded(work)
    viewer.export(made, work / "out", work / "no-page")
    data = work / "out" / "data"
    assert (data / "code" / "texts-loose-0.50-3.js").exists()
    monkeypatch.chdir(experiment)
    viewer.export(folder, work / "out", work / "no-page")
    assert sorted(p.name for p in data.iterdir()) == ["practice", "sets.js"]
