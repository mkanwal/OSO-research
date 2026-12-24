"""The three setups, with scripted clients on toy tasks."""
from dataclasses import replace

import pytest
from toy_run import (BEST, KINDS, MANAGER, PRICES, SHEET, SINGLE, Client, assign, events, of, right, run, task, wrong)

from orchbench.audit import audit_run
from orchbench.money import dollars
from orchbench.prompts import blocks, put
from orchbench.setups import make_setup, rests_on
from orchbench.toy import Script, ToyDomain
from orchbench.types import WHOLE, Check


def shown(request, kind):
    """Blocks of a kind in the newest message."""
    return {b.name: b.body for b in blocks(request.messages[-1].text) if b.kind == kind}


def status(request):
    from orchbench.prompts import read_report
    return read_report(shown(request, "report")[""])


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("reveal", ["given", "interfaces", "hidden"])
@pytest.mark.parametrize("tight", [False, True])
@pytest.mark.parametrize("domain", ["toy", "toy-quiet"])
def test_each_setup_finishes_a_small_task(tmp_path, kind, reveal, tight, domain):
    t = task(4, tight, domain)
    miss = 0.3 if domain == "toy" else 0       # nobody tells a quiet step is wrong; see the redo test
    r, _ = run(KINDS[kind], t, Script(t, miss, 3), folder=tmp_path, reveal=reveal)
    assert (r.status, r.stop, r.ceiling, r.steps_standing, r.steps) == ("finished", "done", True, 4, 4)
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []


@pytest.mark.parametrize("kind", KINDS)
def test_the_last_answer_stands_when_the_money_is_gone(tmp_path, kind):
    t = task(40)
    r, log = run(KINDS[kind], t, budget="0.05", folder=tmp_path)
    assert (r.status, r.stop) == ("failed", "money") and 0 < r.spent <= dollars("0.05")
    last = [e["pieces"] for e in of(log, "propose") if e["ctx"] == "root"][-1]
    final = next(c for c in of(log, "check") if c["level"] == "final" and c["by"] == "root")
    assert {n: sha for n, (sha, _) in final["pieces"].items()} == last
    assert 0 < r.steps_standing == len(final["matched"]) < 40
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []


@pytest.mark.parametrize("kind", KINDS)
def test_the_last_answer_stands_when_the_time_is_up(tmp_path, kind):
    r, _ = run(KINDS[kind], task(19), folder=tmp_path, wall_limit_s=11)
    assert (r.status, r.stop) == ("failed", "time") and r.steps_standing > 0


@pytest.mark.parametrize("kind", KINDS)
def test_the_same_seed_gives_an_identical_log(tmp_path, kind):
    logs = []
    for i, seed in enumerate((1, 1, 2)):
        run(KINDS[kind], task(9), folder=tmp_path / str(i), seed=seed)
        logs.append((tmp_path / str(i) / "logs" / "run.jsonl").read_bytes())
    assert logs[0] == logs[1] != logs[2]


@pytest.mark.parametrize("kind", KINDS)
def test_no_final_verdict_reaches_a_setup(tmp_path, kind):
    """With every final verdict turned around, the same prompts are sent and the same answers proposed."""
    class Reversed(ToyDomain):
        def check(self, task, goal, files, level, reveal):
            c = super().check(task, goal, files, level, reveal)
            return c if level == "visible" else Check(not c.ok, "wrong" if c.ok else "ok")
    logs = []
    for domain in (ToyDomain(), Reversed()):
        _, log = run({**KINDS[kind], **({"k": 4} if kind == "best_of" else {})}, task(6), domain=domain,
                     folder=tmp_path / str(len(logs)))
        first = next(i for i, e in enumerate(log) if e.get("level") == "final")
        logs.append((log[:first], log[-1]["status"]))
        assert not {"call", "propose", "refused"} & {e["e"] for e in log[first:]}
    assert logs[0][0] == logs[1][0] and {s for _, s in logs} == {"finished", "failed"}

# ---- the shared loop -------------------------------------------------------------------------


def test_a_long_conversation_refused_at_the_cap_is_cleared_and_tried_once_more(tmp_path):
    """1,000 tokens a message are held at 0.005 each: from the third call on only a fresh conversation fits."""
    t = task(4)
    client = Client(lambda r, n: right(t, t.nodes[n].name), bound=lambda r: 1000 * len(r.messages))
    r, log = run(SINGLE, t, client, budget="0.0243", folder=tmp_path)
    assert r.status == "finished"
    assert [c["turn"] for c in of(log, "call")] == [1, 3, 1, 1] and len(of(log, "refused")) == 2
    assert shown(client.requests[2], "piece").keys() == {"n01", "n02"}     # what it knows goes with it
    r, log = run(SINGLE, t, Client(lambda r, n: "", bound=lambda r: 1000 * len(r.messages)), budget="0.0205", folder=tmp_path)
    assert r.stop == "money" and [e["e"] for e in log if e["e"] in ("call", "refused")][-2:] == ["refused", "refused"]


def test_a_prompt_that_the_model_cannot_read_is_never_sent(tmp_path, monkeypatch):
    """The memory is cleared, as for lack of money. If even the first message is too long, the run has failed."""
    t = task(4)
    monkeypatch.setitem(PRICES.context, "sim-strong", 4000)
    client = Client(lambda r, n: right(t, t.nodes[n].name), bound=lambda r: 1000 * len(r.messages))
    r, log = run(SINGLE, t, client, folder=tmp_path)
    assert (r.status, r.stop) == ("finished", "done") and [c["turn"] for c in of(log, "call")] == [1, 3, 1, 3]
    assert [c["max_output"] for c in of(log, "call")] == [1000] * 4
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []
    for kind in KINDS.values():
        for window, calls in ((1100, 0), (1500, 1)):                       # room for 100 tokens, or 500, of reply
            monkeypatch.setitem(PRICES.context, "sim-strong", window)
            bound = iter([1000] * calls + [2000] * 99)
            r, log = run({**kind, "worker_model": "sim-strong"} if kind is MANAGER else kind, t,
                         Client(lambda r, n: "", bound=lambda r: next(bound)), folder=tmp_path)
            assert (r.status, r.stop) == ("failed", "length") and [c["max_output"] for c in of(log, "call")] == [500] * calls
            assert r.unspent_refused == 0 and audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []


def test_a_piece_that_nobody_could_check_is_handed_in_where_there_is_nothing_better():
    """A call costs $0.0024 and a check $0.01. After the first check, of a wrong target, one more call fits, but no
    check."""
    t = task(4)
    whole = right(t, *t.reference)
    for kind, budget in (("single", "0.0245"), ("manager", "0.0269")):
        def say(r, n):
            if r.kind == "plan":
                return assign(t, "target")
            return wrong(t, "target") if n == 0 else whole
        client = Client(say, bound=lambda r: 1000)
        r, _ = run({**KINDS[kind], "worker_model": "sim-strong"} if kind == "manager" else KINDS[kind], t, client,
                   budget=budget, check_usd_per_second="0.01")
        assert (r.status, r.stop) == ("finished", "money"), kind


def test_memory_is_cleared_after_so_many_failures_in_a_row():
    t = task(4)
    replies = [right(t, "n01"), "", wrong(t, "n02"), "", right(t, "n02"), "", "", "", right(t, "n03", "target")]
    client = Client(lambda r, n: replies[n])
    r, _ = run({**SINGLE, "fresh_after": 3}, t, client)
    assert r.status == "finished"
    assert [len(q.messages) for q in client.requests] == [1, 3, 5, 7, 1, 3, 5, 7, 1]


def test_a_reply_without_a_piece_is_told_so_and_counts_as_a_try():
    t = task(4)
    client = Client(lambda r, n: ["nothing", put("piece", "n01", "x")[:-3], right(t, *t.reference)][n])
    r, _ = run(SINGLE, t, client)
    assert r.status == "finished"
    for q in client.requests[1:]:
        assert "no complete piece" in q.messages[-1].text and "" in shown(q, "report")


@pytest.mark.parametrize("reveal", ["given", "hidden"])
def test_an_ok_piece_is_replaced_only_by_an_ok_one(reveal):
    t = task(4)
    replies = [right(t, "n01"), wrong(t, "n01"), wrong(t, "n02"), wrong(t, "n02", "looks-right"),
               right(t, "n02", "n03", "target")]
    client = Client(lambda r, n: replies[n])
    r, _ = run(SINGLE, t, client, reveal=reveal)
    assert r.status == "finished" and len(client.requests) == 5
    assert "n01 was not kept" in client.requests[2].messages[-1].text and status(client.requests[2])["n01"] == "ok"
    assert status(client.requests[3])["n02"] == "wrong" and status(client.requests[4])["n02"] == "ok"


def test_given_drops_a_piece_nobody_asked_for():
    t = task(4)
    client = Client(lambda r, n: [put("piece", "extra", "x") + "\n" + right(t, "n01"), right(t, *t.reference)][n])
    r, _ = run(SINGLE, t, client, reveal="given")
    assert "extra was dropped" in client.requests[1].messages[-1].text and status(client.requests[1]) == {"n01": "ok"}
    assert r.status == "finished"


def test_only_what_the_checks_said_is_in_the_result_lines(tmp_path):
    t = task(4, domain="toy")
    replies = [wrong(t, "n01", "looks-right"), right(t, "n01"), wrong(t, "n02"), right(t, "n02", "n03", "target")]
    _, log = run(SINGLE, t, Client(lambda r, n: replies[n]), folder=tmp_path)
    got = [(e["piece"], e["matched"], e["in_final"], e["used_in_final"]) for e in of(log, "result")]
    assert got == [("n01", None, False, False), ("n01", "n01", True, True)] + [
        (n, n, True, True) for n in ("n02", "n03", "target")]



@pytest.mark.parametrize("kind", KINDS)
def test_a_broken_helper_blocks_no_setup(tmp_path, kind):
    """The first reply holds a helper that is wrong and that nothing needs, and it is never sent again."""
    t = task(4)
    def say(r, n):
        if r.kind == "plan":
            return assign(t, "target")
        return put("piece", "helper", "junk") + "\n" + right(t, "n01") if n == 0 else right(t, *t.reference)
    r, log = run(KINDS[kind], t, Client(say), budget="0.2", folder=tmp_path)
    assert (r.status, r.stop) == ("finished", "done") and "helper" not in of(log, "propose")[-1]["pieces"]
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []


def test_a_right_answer_with_a_spoilt_copy_of_a_good_piece_is_seen():
    t = task(4)
    replies = [right(t, "n01"), wrong(t, "n01") + "\n" + right(t, "n02", "n03", "target")]
    r, _ = run(SINGLE, t, Client(lambda r, n: replies[n]))
    assert r.status == "finished"


def test_a_piece_the_target_does_not_need_is_taken_out_and_the_agent_hears_of_it():
    t = task(4)
    replies = [put("piece", "helper", "junk") + "\n" + right(t, "n01", "n02", "target"), right(t, "n03")]
    client = Client(lambda r, n: replies[n])
    r, _ = run(SINGLE, t, client)
    said = client.requests[1].messages[-1].text
    assert r.status == "finished" and "helper was taken out (wrong)" in said and "helper" not in status(client.requests[1])


class Assumes(ToyDomain):
    """As in Lean, a piece `TEXT by NAME` is `ok` while NAME is there, even if NAME itself is wrong. The piece
    `helper` is right if it says `good`."""

    def check(self, task, goal, files, level, reveal):
        c = super().check(task, goal, {n: t.split(" by ")[0] for n, t in files.items() if n != "helper"}, level, reveal)
        status = {**c.pieces, **({"helper": "ok" if files["helper"] == "good" else "wrong"} if "helper" in files else {})}
        status |= {n: "error" for n, t in files.items() if " by " in t and t.split(" by ")[1] not in files}
        ok = c.ok and set(status.values()) == {"ok"}
        return Check(ok, "ok" if ok else "wrong", "", status, matched=c.matched)


def resting(t, name, on):
    return put("piece", name, f"{t.reference[name]} by {on}")


def test_a_wrong_piece_that_the_target_rests_on_is_not_taken_out(tmp_path):
    t = task(4)
    replies = ["\n".join([right(t, "n01", "n03"), resting(t, "n02", "helper"), resting(t, "target", "n02"),
                          put("piece", "helper", "bad")]), put("piece", "helper", "good")]
    client = Client(lambda r, n: replies[n])
    r, log = run(SINGLE, t, client, domain=Assumes(), folder=tmp_path)
    assert r.status == "finished" and [c["level"] for c in of(log, "check")] == ["visible", "visible", "final"]
    assert status(client.requests[1]) == {**dict.fromkeys(t.reference, "ok"), "helper": "wrong"}


@pytest.mark.parametrize("tries,agents", [(4, ["r1-n02"] * 2), (1, ["r1-n02"])])
def test_an_item_is_not_finished_or_merged_while_what_it_rests_on_is_wrong(tries, agents):
    t = task(4)
    def solve(goal, r, n):
        if goal != "n02" or "r2" in r.agent:
            return right(t, goal)
        return put("piece", "helper", "good") if n else resting(t, "n02", "helper") + "\n" + put("piece", "helper", "bad")
    client = team([assign(t, *t.reference), assign(t, "n02", "target")], solve)
    r, _ = run({**MANAGER, "tries": tries}, t, client, domain=Assumes())
    assert r.status == "finished" and [q.agent.split("/")[1] for q in client.requests if "r1-n02" in q.agent] == agents
    if tries == 1:
        assert shown(client.requests[-3], "piece").keys() == {"n01", "n03"}


@pytest.mark.parametrize("domain,text", [
    ("lean", "/- unlike\nhelper -/ theorem target : T := n01 -- not helper"),
    ("code", 'def target(xs):\n    """Does not need\n    helper."""\n    return n01(xs)  # nor helper')])
def test_a_piece_named_only_in_a_comment_is_not_rested_on(domain, text):
    files = {"target": text, "n01": "helper2", "helper": "junk"}
    assert rests_on("target", files, domain) == {"target", "n01"}

# ---- manager ---------------------------------------------------------------------------------


def team(plans, solve, **more):
    """A client whose boss sends `plans` in turn; solve(name of the goal, request, n) answers for the workers."""
    def say(r, n):
        if r.kind == "plan":
            return plans[n]
        return solve(next(b.name for b in blocks(r.messages[0].text) if b.kind == "goal"), r, n)
    return Client(say, **more)


def test_items_wait_for_what_they_build_on_and_the_rest_runs_side_by_side(tmp_path):
    t = task(4, tight=False)                              # n01, n02, n03 -> target
    client = team([assign(t, "target", "n01", "n02", "n03")], lambda goal, r, n: right(t, goal))
    r, log = run(MANAGER, t, client, folder=tmp_path)
    assert r.status == "finished" and [c["t0"] for c in of(log, "call")] == [0, 1, 1, 1, 3]
    last = client.requests[-1]
    assert last.agent == "root/r1-target/worker" and shown(last, "piece").keys() == {"n01", "n02", "n03"}
    assert last.model == "sim-cheap" and client.requests[0].model == "sim-strong"


def test_given_items_do_not_wait_and_take_their_statement_from_the_view(tmp_path):
    t = task(4)
    plan = "\n".join(put("assign", n, "do it", after) for n, after in
                     [("n01", ("target",)), ("n02", ()), ("n03", ()), ("target", ("n01",)), ("other", ())])
    client = team([plan], lambda goal, r, n: right(t, goal))
    r, log = run(MANAGER, t, client, folder=tmp_path, reveal="given")
    assert r.status == "finished" and [c["t0"] for c in of(log, "call")] == [0, 1, 1, 1, 1]
    assert shown(client.requests[1], "goal") == {"n01": t.nodes[0].statement}


def test_an_item_naming_an_ok_piece_gets_it_redone():
    """Every present piece looks `ok` in toy-quiet; only the whole tells that n01 is wrong."""
    t = task(4, domain="toy-quiet")
    def solve(goal, r, n):
        assert goal not in shown(r, "piece")
        return wrong(t, goal) if goal == "n01" and "r1" in r.agent else right(t, goal)
    client = team([assign(t, "n01", "n02", "n03", "target"), assign(t, "n01")], solve)
    r, _ = run(MANAGER, t, client)
    assert r.status == "finished" and len(client.requests) == 7
    assert shown(client.requests[5], "piece").keys() == t.reference.keys()
    assert set(status(client.requests[5]).values()) == {"ok"} and "The whole answer: wrong" in client.requests[5].messages[0].text


def test_a_failed_item_stops_what_builds_on_it_and_the_boss_hears_of_it():
    t = task(4, tight=True)                               # a chain
    names = list(t.reference)
    solve = lambda goal, r, n: wrong(t, goal) if goal == "n02" and "r1" in r.agent else right(t, goal)
    client = team([assign(t, *names), assign(t, *names[1:])], solve)
    r, _ = run(MANAGER, t, client)
    assert r.status == "finished"
    agents = [q.agent for q in client.requests]
    assert agents == ["root/boss", "root/r1-n01/worker"] + ["root/r1-n02/worker"] * 4 + ["root/boss"] + [
        f"root/r2-{n}/worker" for n in names[1:]]
    again = client.requests[6]
    assert len(again.messages) == 1 and shown(again, "piece").keys() == {"n01"}
    assert "Items not finished: n02, n03, target." in again.messages[0].text


def test_good_pieces_of_an_unfinished_item_are_kept():
    t = task(6)
    names = list(t.reference)
    plan = put("assign", "target", "all of it")
    client = team([plan] * 2, lambda goal, r, n: right(t, names[n if "r1" in r.agent else n + 4]))
    r, _ = run(MANAGER, t, client)
    assert r.status == "finished" and len(client.requests) == 1 + 4 + 1 + 2


@pytest.mark.parametrize("plan,said", [
    ("no items", "no usable item"), (put("assign", "Bad_Name", "x"), "no usable item"),
    (put("assign", "n01", "  "), "no usable item"),
    (put("assign", "a", "x", ("b",)) + "\n" + put("assign", "b", "x", ("a",)), "wait for each other: a, b, a"),
    (put("assign", "a", "x", ("a",)), "wait for each other: a, a")])
def test_a_plan_that_cannot_run_is_reported_back(plan, said):
    t = task(4)
    client = team([plan, assign(t, *t.reference)], lambda goal, r, n: right(t, goal))
    r, _ = run(MANAGER, t, client)
    assert r.status == "finished" and said in client.requests[1].messages[0].text


def test_names_in_after_that_are_not_items_are_ignored():
    t = task(4)
    plan = "\n".join(put("assign", n, "x", ("nowhere",)) for n in t.reference)
    r, _ = run(MANAGER, t, team([plan], lambda goal, r, n: right(t, goal)))
    assert r.status == "finished"


class Loads(ToyDomain):
    """As in hidden code, every piece that loads is `ok`: here, all but the text `junk`."""

    def check(self, task, goal, files, level, reveal):
        c = super().check(task, goal, files, level, reveal)
        return c if level == "final" else replace(c, pieces={n: "wrong" if t == "junk" else "ok" for n, t in files.items()})


def test_two_helpers_of_one_name_are_not_mixed_up_in_silence():
    """n01 and n02 are made side by side, each with its own `aux`. The first to come in stays."""
    t = task(4)
    def solve(goal, r, n):
        return right(t, goal) + ("\n" + put("piece", "aux", f"for {goal}") if goal in ("n01", "n02") else "")
    client = team([assign(t, "n01", "n02")] * 2, solve)
    run(MANAGER, t, client, domain=Loads(), budget="0.05")
    again = next(q for q in client.requests if q.agent == "root/boss" and q is not client.requests[0]).messages[0].text
    assert "Items not finished: n02." in again and "n02 came with its own aux" in again
    assert put("piece", "aux", "for n01") in again and put("piece", "n02", t.reference["n02"]) in again


def test_a_worker_that_solves_the_whole_is_not_held_up_by_a_name():
    """n01 loads but is wrong. The target's worker makes all pieces, n01 too, and its set passes."""
    t = task(4)
    client = team([assign(t, "n01") + "\n" + put("assign", "target", "all of it")],
                  lambda goal, r, n: wrong(t, "n01") if goal == "n01" else right(t, *t.reference))
    r, _ = run(MANAGER, t, client, domain=Loads())
    assert r.status == "finished" and len(client.requests) == 3


@pytest.mark.parametrize("inner", [SINGLE, MANAGER])
def test_many_tries_at_the_cap_are_not_a_runaway(tmp_path, inner):
    t = task(13)
    r, log = run({**BEST, "k": 30, "inner": inner}, t, Script(t, 0.2, 1), budget="0.4", folder=tmp_path)
    assert len(of(log, "refused")) > 50 and r.stop in ("done", "money")


def test_a_long_plan_at_the_cap_is_out_of_money_not_a_runaway(tmp_path):
    t = task(4)
    plan = "\n".join(put("assign", f"p{i}", "x") for i in range(90))
    r, log = run(MANAGER, t, team([plan], lambda goal, r, n: ""), budget="0.05", folder=tmp_path)
    assert (r.status, r.stop) == ("failed", "money") and len(of(log, "refused")) < 12

# ---- best of k -------------------------------------------------------------------------------


def tries(t, answers, pick="", **more):
    """A client whose try number i sends answers[i] and then nothing more."""
    def say(r, n):
        if r.kind == "pick":
            return pick
        i = int(r.agent.split("/")[1][3:]) - 1
        return answers[i] if n == 0 else ""
    return Client(say, **more)


def test_different_passing_answers_go_to_one_pick(tmp_path):
    t = task(4)
    good = right(t, *t.reference)
    bad = right(t, "n01", "n02", "n03") + "\n" + wrong(t, "target", "looks-right")
    for pick, status, asked in [(put("pick", "2"), "finished", True), (put("pick", "1"), "failed", True),
                                ("I like the second", "failed", True), (put("pick", "7"), "failed", True)]:
        client = tries(t, [bad, good, bad], pick)
        r, _ = run(BEST, t, client)
        assert (r.status, r.stop, r.ceiling) == (status, "done", True)
        picks = [q for q in client.requests if q.kind == "pick"]
        assert len(picks) == 1 and picks[0].agent == "root/picker"
        choices = shown(picks[0], "choice")
        assert choices.keys() == {"1", "2"} and all(text in choices["2"] for text in t.reference.values())
    client = tries(t, [good, "", good])
    r, _ = run(BEST, t, client, budget="0.2")
    assert r.status == "finished" and not any(q.kind == "pick" for q in client.requests)    # nothing to choose


def test_the_first_candidate_stands_if_the_pick_is_refused(tmp_path):
    t = task(4)
    good, bad = right(t, *t.reference), "\n".join(wrong(t, n, "looks-right") for n in t.reference)
    r, log = run({**BEST, "pick_reserve": "0"}, t, tries(t, [good, bad, bad], seconds=1.0,
                 bound=lambda r: 1000 if r.kind == "solve" else 10**6), budget="0.1", folder=tmp_path)
    assert r.status == "finished" and [e["agent"] for e in of(log, "refused")] == ["root/picker"]


def test_if_none_passes_the_most_ok_pieces_stand(tmp_path):
    t = task(6)
    for reveal in ("given", "hidden"):
        answers = [right(t, "n01"), right(t, "n01", "n02") + "\n" + wrong(t, "n03"), right(t, "n02", "n04")]
        r, log = run(BEST, t, tries(t, answers), budget="0.2", folder=tmp_path, reveal=reveal)
        assert (r.status, r.stop, r.ceiling, r.steps_standing) == ("failed", "money", False, 2)
        assert [e for e in of(log, "propose") if e["ctx"] == "root"][-1]["pieces"].keys() == {"n01", "n02", "n03"}


def test_each_try_has_its_own_cap(tmp_path):
    r, log = run(BEST, task(28), budget="0.30", folder=tmp_path)
    spent = [sum(c["cost"] for c in of(log, "call") if f"/try{i}/" in c["agent"]) for i in (1, 2, 3)]
    assert all(dollars("0.08") < s <= dollars("0.095") for s in spent)


@pytest.mark.parametrize("first", [True, False])
def test_stop_at_first_closes_the_other_tries(first):
    t = task(6)
    names = list(t.reference)
    say = lambda r, n: right(t, *names) if "try2" in r.agent and n == 1 else right(t, names[n % 6])
    client = Client(say)
    r, _ = run({**BEST, "stop_at_first": first}, t, client)
    asked = [sum(f"try{i}" in q.agent for q in client.requests) for i in (1, 2, 3)]
    assert r.status == "finished" and asked == ([3, 2, 2] if first else [6, 2, 6])     # a call under way ends


def test_a_try_may_be_a_team(tmp_path):
    t = task(9)
    r, log = run({**BEST, "inner": MANAGER}, t, folder=tmp_path)
    assert (r.status, r.stop) == ("finished", "done") and any(c["agent"].startswith("root/try3/r1-n01/") for c in of(log, "call"))
    assert audit_run(tmp_path / "logs" / "run.jsonl", SHEET) == []


@pytest.mark.parametrize("args", [
    {}, {"kind": "swarm"}, {"kind": "single", "model": "m"}, {**SINGLE, "extra": 1}, {**SINGLE, "fresh_after": 0},
    {**SINGLE, "fresh_after": "4"}, {**MANAGER, "tries": 0}, {**MANAGER, "tries": True}, {**BEST, "k": 0},
    {**BEST, "pick_reserve": "1"}, {**BEST, "inner": {"kind": "single"}}, {**BEST, "stop_at_first": None}])
def test_setup_settings_are_strict(args):
    with pytest.raises(ValueError):
        make_setup(args)
