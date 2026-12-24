"""Prices, how much each model can read, and the hard cap. Money is a whole number of 1e-12 dollars, so sums are exact."""
import asyncio
import hashlib
import json
from fractions import Fraction
from pathlib import Path

from orchbench.types import Money, Usage

COLUMNS = ("fresh_in", "cache_write", "cache_read", "output")


def dollars(text: str) -> Money:
    """'0.50' -> money. Refuses anything finer than 1e-12 dollars, and floats."""
    v = Fraction(text) * 10**12 if isinstance(text, str) and "/" not in text else None
    if v is None or v.denominator != 1 or v < 0:
        raise ValueError(f"bad amount {text!r}")
    return int(v)


class PriceSheet:
    def __init__(self, path: str | Path):
        raw = Path(path).read_bytes()
        data = json.loads(raw)
        self.sha256 = hashlib.sha256(raw).hexdigest()
        self.as_of: str = data["as_of"]
        self.models: dict[str, dict[str, Money]] = {}
        self.context: dict[str, int] = {}               # the most tokens of prompt and reply together
        for m, row in data["models"].items():
            context = row.pop("context", None)
            if set(row) != set(COLUMNS) or type(context) is not int or context < 1:
                raise ValueError(f"{m}: needed are `context`, a number of tokens, and prices for exactly {COLUMNS}")
            if any(dollars(p) % 10**6 for p in row.values()):
                raise ValueError(f"{m}: a price is finer than $0.000001 per million tokens")
            self.context[m] = context
            self.models[m] = {c: dollars(p) // 10**6 for c, p in row.items()}      # money per token

    def cost(self, model: str, u: Usage) -> Money:
        return sum(p * getattr(u, c) for c, p in self.models[model].items())

    def worst(self, model: str, input_tokens: int, max_output: int) -> Money:
        """The most a call can cost: all input at the dearest input price, all output used."""
        p = self.models[model]
        return input_tokens * max(p["fresh_in"], p["cache_write"], p["cache_read"]) + max_output * p["output"]

    def output_that_fits(self, model: str, input_tokens: int, room: Money) -> int:
        """Largest max_output whose worst case is within `room` (may be negative)."""
        return (room - self.worst(model, input_tokens, 0)) // max(1, self.models[model]["output"])


class Account:
    """A cap, inside its parents' caps. Always: spent + held <= cap, at every level."""

    def __init__(self, cap: Money, parent: "Account | None" = None):
        self.cap, self.parent, self.spent, self.held = cap, parent, 0, 0
        self.changed: asyncio.Event = parent.changed if parent else asyncio.Event()

    def chain(self):
        a = self
        while a:
            yield a
            a = a.parent

    def tightest(self) -> "Account":
        return min(self.chain(), key=lambda a: a.cap - a.spent - a.held)

    def left(self) -> Money:
        a = self.tightest()
        return a.cap - a.spent - a.held

    def hold(self, amount: Money) -> None:
        if amount < 0 or amount > self.left():
            raise ValueError("hold does not fit")
        for a in self.chain():
            a.held += amount

    def settle(self, held: Money, actual: Money) -> None:
        """Exactly once per hold. Wakes callers waiting for money to come back."""
        for a in self.chain():
            a.held -= held
            a.spent += actual
        self.changed.set()
        self.changed.clear()
