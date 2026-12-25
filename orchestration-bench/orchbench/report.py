"""Turns the scores of one experiment into report.md. Computes nothing: every figure comes from score.py."""
import math
from pathlib import Path

NAMES = {"dollars": "Dollars", "wall_s": "Wall-clock seconds", "fresh_in": "Fresh input tokens",
         "cache_write": "Cache-write tokens", "cache_read": "Cache-read tokens", "output": "Output tokens"}
RAW_ONLY = "raw counts only: a rung has fewer than 5 runs"


def _table(head: list[str], rows: list[list]) -> list[str]:
    def cell(value):           # fault texts may hold anything
        return " ".join(str(value).replace("|", "/").split())
    return ["| " + " | ".join(map(cell, row)) + " |" for row in (head, ["---"] * len(head), *rows)] + [""]


def _show(n: float, ladder: list[int]) -> str:
    return f"below {ladder[0]}" if n < ladder[0] else f"above {ladder[-1]}" if n > ladder[-1] else f"{n:.1f}"


def has_middle(crossing: dict, ladder: list[int]) -> bool:
    """Whether a middle may be shown. Not where the interval is over 1.5 rungs wide: it would look like a finding, and
    can be well off. Nor where both ends read the same."""
    lo, hi = crossing["lo"], crossing["hi"]
    if _show(lo, ladder) == _show(hi, ladder):
        return False
    rungs = max(1, len(ladder) - 1) * math.log(hi / max(lo, 0.1)) / max(math.log(ladder[-1] / ladder[0]), 1e-9)
    return rungs <= 1.5


def _steps(crossing: dict, ladder: list[int]) -> str:
    """'7.1 to 12.0, middle 9.2', with anything off the ladder said in words, and the middle only if it may be shown."""
    mid, lo, hi = (_show(crossing[k], ladder) for k in ("steps", "lo", "hi"))
    if lo == hi:
        return lo
    return f"{lo} to {hi}" + (f", middle {mid}" if has_middle(crossing, ladder) else "")


def _amount(value: float, column: str) -> str:
    return f"${value:,.4g}" if column == "dollars" else f"{value:,.0f}" if value >= 100 else f"{value:.3g}"


def _contrast(c: dict, a: str, b: str, firm: bool = False) -> str:
    winner = {"a": a, "b": b, None: "not resolved"}[c["winner"]]
    return f"{winner}{' (firm)' if firm else ''}, {_ratio(c)}"


def _ratio(c: dict) -> str:
    return f"ratio {c['ratio']:.2f} ({c['lo']:.2f} to {c['hi']:.2f})"


def _cell(cell: dict, ranking: bool) -> list[str]:
    steps, setups = cell["steps"], cell["setups"]
    out = [f"## {cell['ladder']}, ${cell['budget_usd']}, steps {cell['reveal']}", ""]
    out += [f"**Are the tasks sound?** {cell['tasks']['state']}: {cell['tasks']['why']}.", ""]
    if ranking:
        out += [f"- **{team}** {v['text']}.{' What it beats, it beats firmly.' if v['firm'] else ''}"
                for team, v in cell["verdicts"].items()]
        out += [""]
    out += ["**Hardest task, in steps** (95% interval, and its middle where it is narrow)", ""]
    rows = []
    for name, s in setups.items():
        lines = [(name, s["fit"], "; ".join(s["notes"]))]
        if "ceiling" in s:
            lines.append((f"{name}: checker's pick, not a competitor", s["ceiling"]["fit"], ""))
        for label, fit, notes in lines:
            shown = [_steps(fit["half"], steps), _steps(fit["most"], steps), f"{fit['slope']:.2f}"] if fit else \
                [RAW_ONLY, "", ""]
            rows.append([label, *shown, s["voids"], f"${s['refused_usd']:.4g}", notes])
    out += _table(["Setup", "Finishes 50%", "Finishes 80%", "Fall in log-odds per rung", "Void runs",
                   "Mean money left when refused", "Notes"], rows)
    out += ["**Finished runs of all runs, per rung** (fitted chance in brackets)", ""]
    rows = []
    for name, s in setups.items():
        lines = [(name, s["wins"], s["fit"])]
        if "ceiling" in s:
            lines.append((f"{name}: checker's pick, not a competitor", s["ceiling"]["wins"], s["ceiling"]["fit"]))
        for label, wins, fit in lines:
            rows.append([label, *(f"{w}/{n}" + (f" ({fit['curve'][i]:.2f})" if fit else "")
                                  for i, (w, n) in enumerate(zip(wins, s["runs"])))])
    out += _table(["Setup", *(f"{n} steps" for n in steps)], rows)
    if cell["contrasts"]:
        out += ["**Team against baseline** (ratio of steps; 50% decides, 80% is shown only)", ""]
        out += _table(["Team", "Baseline", "Better at 50%", "At 80%, no winner named"],
                      [[c["team"], c["baseline"], _contrast(c["half"], c["team"], c["baseline"], c["firm"]),
                        _ratio(c["most"])] for c in cell["contrasts"]])
    for n in dict.fromkeys(e["steps"] for e in cell["costs"]):
        out += _costs(n, [e for e in cell["costs"] if e["steps"] == n], cell, ranking)
    return out


def _costs(steps: int, entries: list[dict], cell: dict, ranking: bool) -> list[str]:
    out = [f"**Cost of finishing at {steps} steps** (spending of all runs ÷ runs finished, 95% interval)", ""]
    i = cell["steps"].index(steps)
    for e in entries:
        rows = []
        for name, s in cell["setups"].items():
            rate = f"{s['wins'][i]}/{s['runs'][i]}"
            if name not in e["setups"]:
                rows.append([name, rate, "fewer than 5 runs", "", ""] + [""] * 2 * ranking)
                continue
            cost = e["setups"][name]
            if cost is None:
                rows.append([name, rate, "no finished run", "", ""] + [""] * 2 * ranking)
                continue
            show = {k: _amount(v, e["column"]) for k, v in cost.items()}
            row = [name, rate, f"{show['cost']} ({show['lo']} to {show['hi']})", show["median"], show["p90"]]
            if ranking:
                mine = [(c, "a" if c["a"] == name else "b", c["b"] if c["a"] == name else c["a"])
                        for c in e["contrasts"] if name in (c["a"], c["b"])]
                row += [", ".join(other for c, side, other in mine if c["winner"] == side) or "-",
                        ", ".join(other for c, _, other in mine if c["winner"] is None) or "-"]
            rows.append(row)
        out += _table([NAMES[e["column"]], "Finished", "Per finished task", "Median run", "90th percentile run"]
                      + ["Placed above", "Not resolved against"] * ranking, rows)
    return out


def write(folder: Path, scores: dict) -> Path:
    cells, ranking = scores["cells"], scores["purpose"] == "ranking"
    out = [f"# Results: {scores['name']}", ""]
    if scores["unfinished"]:
        out += ["**This experiment is unfinished. Runs are missing here:**", ""]
        out += [f"- {u}" for u in scores["unfinished"]] + [""]
    for c in cells:
        if c["tasks"]["state"] == "does not fall":
            out += [f"**{c['ladder']}, ${c['budget_usd']}: {c['tasks']['why']}.**", ""]
    out += ["**Settings that differ from the client's decisions:** " + ("" if scores["differences"] else "none."), ""]
    out += [f"- {d}" for d in scores["differences"]] + [""] * bool(scores["differences"])
    out += [f"Prices: {scores['prices']}. Main budget: ${scores['main_budget_usd']}.", ""]
    if ranking:
        n, tables = scores["cells_tested"], scores["cost_tables_tested"]
        out += [f"Cells tested: {n} of {len(cells)} (a cell is one ladder at one budget). By chance alone, expect at most "
                f"{0.05 * n:.2g} of them to name a false winner on the hardest task finished half the time. A firm win "
                "holds even at the stricter level that allows for all cells together. \"Not resolved\" means these "
                "runs cannot tell, not that the two are equal.", "",
                f"The cost tables come on top: {tables} compare setups, and by chance alone at most {0.05 * tables:.2g} "
                "of them place a setup wrongly. No cost result is marked firm.", ""]
    else:
        out += ["For diagnosis only: no places and no verdicts.", ""]
    main = [c for c in cells if c["budget_usd"] == scores["main_budget_usd"]]
    if ranking:
        out += [f"## At the main budget, ${scores['main_budget_usd']}", ""]
        out += _table(["Ladder", "Team", "Verdict", "Are its wins firm?"],
                      [[c["ladder"], team, v["text"],
                        "yes" if v["firm"] else "-" if v["text"].startswith(("beats neither", "no verdict")) else "no"]
                       for c in main for team, v in c["verdicts"].items()])
    for cell in main + [c for c in cells if c not in main]:
        out += _cell(cell, ranking)
    out += ["## Void runs", "", "Runs where something of ours broke. They count for nothing above.", ""]
    out += _table(["Setup", "Ladder", "Budget", "Steps", "Cause", "Runs"],
                  [[v["setup"], v["ladder"], f"${v['budget_usd']}", v["steps"], v["cause"], v["count"]]
                   for v in scores["voids"]]) if scores["voids"] else ["None.", ""]
    if scores["cut_off"]:
        cut = ", ".join(f"{n} of {setup}" for setup, n in scores["cut_off"].items())
        out += [f"**Runs cut off before their end and done again: {cut}.** The program was stopped during these. With real "
                "models the second try can end otherwise, so ask why it was stopped.", ""]
    out += ["The logs agree with each other and with the experiment. `audit FOLDER --again` was not part of this: it "
            "does again what can be done again.", ""]
    path = Path(folder) / "report.md"
    path.write_text("\n".join(out))
    return path
