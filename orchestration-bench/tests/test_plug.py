"""An organisation defined outside setups.py plugs in by one line."""
from toy_run import of, run, task

from orchbench.setups import SETUPS, work


class Pair:
    def __init__(self, model):
        self.model = model

    async def run(self, ctx):
        agent = ctx.agent("one-of-ours", "pair", self.model)
        await work(ctx, agent, ctx.view.goals, {}, whole=True, tries=None, fresh_after=None)


def test_a_setup_from_outside(tmp_path, monkeypatch):
    monkeypatch.setitem(SETUPS, "pair", Pair)
    r, log = run({"kind": "pair", "model": "sim-strong"}, task(4), folder=tmp_path)
    assert r.status == "finished" and {c["agent"] for c in of(log, "call")} == {"root/one-of-ours"}
