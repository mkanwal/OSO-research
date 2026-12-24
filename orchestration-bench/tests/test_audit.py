"""The audit finds what was changed in a log."""
import hashlib
import json

import pytest
from toy_run import BEST, MANAGER, SHEET, run, task

from orchbench.audit import CHECK_LIMIT_S, _unwritten, audit_run
from orchbench.prompts import pieces, put
from orchbench.store import get_domain


@pytest.fixture
def logged(tmp_path):
    r, log = run(MANAGER, task(9), budget="0.5", folder=tmp_path, check_usd_per_second="0.001", check_seconds=0.3)
    assert r.status == "finished"
    path = tmp_path / "logs" / "run.jsonl"
    assert audit_run(path, SHEET) == []

    def rewrite(edit):
        events = [json.loads(json.dumps(e)) for e in log]
        edit(events)
        path.write_text("".join(json.dumps(e) + "\n" for e in events))
        return audit_run(path, SHEET)
    return rewrite


def first(events, kind, **match):
    return next(e for e in events if e["e"] == kind and all(e[k] == v for k, v in match.items()))


def change(kind, key, value, **match):
    def edit(events):
        e = first(events, kind, **match)
        e[key] = value(e[key]) if callable(value) else value
    return edit


def drop(events):
    del events[4]


def renumbered(edit):
    def go(events):
        edit(events)
        for i, e in enumerate(events):
            e["n"] = i + 1
    return go


def all_at_once(events):
    for e in events:
        if e["e"] == "call":
            e["t0"] = 0


def swap_answer(events):
    last = [e for e in events if e["e"] == "propose" and e["ctx"] == "root"][-1]
    last["pieces"]["n01"] = last["pieces"]["n02"]


@pytest.mark.parametrize("edit,problem", [
    (drop, "lines are missing"), (renumbered(lambda e: e.remove(first(e, "call"))), "call numbers"),
    (lambda e: e.pop(), "not complete"), (renumbered(lambda e: e.append(e[2])), "not complete"),
    (renumbered(lambda e: e.insert(3, dict(e[-1]))), "goes on after its end"),
    (change("call", "cost", lambda c: c - 1), "wrong cost"), (change("call", "output", 1), "wrong cost"),
    (change("call", "hold", 0), "cost above its hold"), (change("call", "output", 9999), "more tokens"),
    (change("call", "call", 2), "call numbers"), (all_at_once, "more calls and checks"),
    (change("check", "cost", 5), "wrong cost"), (change("end", "spent", 5), "do not add up to `spent`"),
    (change("end", "status", "failed"), "status is not"), (change("end", "ceiling", False), "`ceiling`"),
    (change("check", "ok", False, level="final"), "status is not"), (swap_answer, "status is not"),
    (change("call", "reply_sha", "0" * 64), "is missing"), (change("start", "price_sha", "0"), "price sheet"),
    (change("end", "usage", lambda u: {**u, "output": 1}), "tokens do not add up"),
    (lambda e: e[0]["spec"].update(budget_usd="0.001"), "more than the budget"),
    (change("end", "wall_s", 0.0), "wall_s"), (change("end", "wall_s", lambda s: s + 1), "wall_s"),
    (change("end", "setup", "other"), "`setup`"), (change("end", "budget_usd", "9"), "`budget_usd`"),
    (change("end", "task_id", "x"), "`task_id`"), (change("end", "reveal", "given"), "`reveal`"),
    (change("end", "run_id", "x"), "`run_id`"), (change("end", "steps", 40), "domain, kind and steps"),
    (change("end", "kind", "tight"), "domain, kind and steps"), (change("end", "domain", "code"), "domain, kind and steps"),
    (change("end", "steps_standing", 99), "`steps_standing`"), (change("end", "unspent_refused", -1), "`unspent_refused`"),
    (change("end", "stop", "money"), "`stop`"), (change("end", "stop", "time"), "`stop`"),
    (change("end", "stop", "setup_error"), "`stop`"), (change("end", "stop", "tired"), "`stop`"),
    (lambda e: e[-1].update(status="void", stop="our side broke: x"), "does not show the cause"),
    (lambda e: e[-1].update(status="void", stop="meter breach: none"), "does not show the cause"),
    (lambda e: e[-1].update(status="void", stop="bad luck"), "does not show the cause"),
    (lambda e: first(e, "call").pop("hold"), "cannot read")])
def test_an_edited_log_is_caught(logged, edit, problem):
    assert any(problem in p for p in logged(edit))


def test_a_run_that_stopped_short_is_not_done(tmp_path):
    run(MANAGER, task(40), budget="0.05", folder=tmp_path)
    path = tmp_path / "logs" / "run.jsonl"
    assert audit_run(path, SHEET) == []
    path.write_text(path.read_text().replace('"stop": "money"', '"stop": "done"'))
    assert audit_run(path, SHEET) == ["`stop` is not what the log shows"]


def test_an_edited_text_is_caught(tmp_path):
    run(BEST, task(4), folder=tmp_path)
    text = sorted((tmp_path / "texts").iterdir())[0]
    text.write_text("something else")
    assert any("was changed" in p for p in audit_run(tmp_path / "logs" / "run.jsonl", SHEET))


def test_the_audit_shares_no_code_with_the_meter():
    """All it takes from us is the rule that places the extra runs, which has nothing to do with money."""
    import orchbench.audit
    ours = [line.strip() for line in open(orchbench.audit.__file__) if "import" in line and "orchbench" in line]
    assert ours == ["from orchbench.score import next_rung as choose"]


def test_the_audit_knows_how_long_each_domain_lets_a_check_take():
    assert CHECK_LIMIT_S == {name: get_domain(name).check_limit_s for name in ("code", "lean", "toy", "toy-quiet")}


def test_a_piece_is_written_when_an_agent_gave_it_whole_under_its_name(tmp_path):
    odd = {"a": "", "b": "x\n", "c": "\r\n=== piece\n", "d": "é\ud800 (.*", "e": "=== end"}
    said = "\n".join(put("piece", n, text) for n, text in odd.items()) + "\n=== piece f ===\ncut off"
    assert pieces(said) == odd

    def sha(text):
        data = text.encode(errors="surrogatepass")
        (tmp_path / hashlib.sha256(data).hexdigest()).write_bytes(data)
        return hashlib.sha256(data).hexdigest()

    def unwritten(files, stop="end"):
        return len(_unwritten([{"n": 1, "e": "call", "stop": stop, "reply_sha": sha(said)},
                               {"n": 2, "e": "propose", "pieces": {n: sha(x) for n, x in files.items()}}], tmp_path))
    assert unwritten(odd) == 0 and unwritten(odd, "error") == len(odd)
    for name, text in (("f", "cut off"), ("b", "x"), ("b", ""), ("a", "x\n"), ("g", "")):
        assert unwritten({name: text}) == 1, (name, text)
