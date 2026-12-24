"""The toy domain and its scripted client."""
import pytest
from toy_run import task

from orchbench.toy import ToyDomain
from orchbench.types import WHOLE


@pytest.mark.parametrize("steps", [3, 13, 40])
@pytest.mark.parametrize("tight", [False, True])
@pytest.mark.parametrize("domain", ["toy", "toy-quiet"])
def test_tasks_are_valid_and_the_same_for_the_same_seed(steps, tight, domain):
    t, d = task(steps, tight, domain), ToyDomain(domain)
    assert d.validate(t) == [] and t == task(steps, tight, domain) != task(steps, tight, domain, seed=6)
    assert t.steps == len(t.nodes) == steps and t.nodes[-1].name == "target"
    assert len({n.statement for n in t.nodes}) == steps and all(150 < len(n.statement) < 250 for n in t.nodes)


def test_views_show_no_answers_and_hidden_no_steps():
    t = task(9)
    for reveal in ("given", "interfaces", "hidden"):
        v = ToyDomain().view(t, reveal)
        shown = v.text + "".join(g.statement for g in v.goals)
        assert not any(text in shown for text in t.reference.values())
        assert len(v.goals) == (9 if reveal == "given" else 1) and v.goals[-1].name == "target"
    assert not any(n.statement in v.text or n.name in v.text for n in t.nodes[:-1])


def test_what_the_checks_say():
    t = task(4)
    slip = {b.node: b.text for b in t.broken if b.passes_visible}["n01"]
    bad = {b.node: b.text for b in t.broken if not b.passes_visible}["n02"]
    loud, quiet = ToyDomain(), ToyDomain("toy-quiet")
    files = {**t.reference, "n01": slip, "n02": bad}
    c = loud.check(t, WHOLE, files, "visible", "hidden")
    assert (c.ok, c.why, c.feedback) == (False, "wrong", "") and c.matched == {"n03": "n03", "target": "target"}
    assert c.pieces == {"n01": "ok", "n02": "wrong", "n03": "ok", "target": "ok"}
    assert loud.check(t, WHOLE, files, "final", "hidden").pieces["n01"] == "wrong"
    c = quiet.check(t, WHOLE, files, "visible", "hidden")
    assert not c.ok and set(c.pieces.values()) == {"ok"}
    assert quiet.check(t, WHOLE, {}, "final", "hidden").why == "missing"
    assert loud.check(t, "n01", {"n01": slip}, "visible", "given").ok and not loud.check(t, "n02", files, "visible", "given").ok
